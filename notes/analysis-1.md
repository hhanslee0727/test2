# 문제 1 원인 분석 — 상품 목록이 점점 느려진다

- 근거: `docs/request-1.md` · `docs/rules-1.md` · `notes/problems.md` 요청 1 · `harness/CONTRACT-1.md` 「재현」 표
- 이번에는 코드를 고치지 않았다. 아래 「추측」이라고 적은 것은 실행해서 확인하지 않은 것이다.

## 1. 코드 따라가기 (주소 → 뷰 → 템플릿 → 모델)

| 순서 | 위치 | 하는 일 | 나가는 쿼리 |
|---|---|---|---|
| 주소 | `catalog/urls.py:9` | `products/` → `views.product_list` | — |
| 뷰 | `catalog/views.py:29` | `Product.objects.filter(is_active=True).order_by(...)` — `select_related` · `prefetch_related` · `annotate`가 없다 | 상품 목록 1번 (템플릿에서 처음 평가될 때) |
| 뷰 | `catalog/views.py:33` | `?category=`가 있으면 `get_object_or_404(Category, slug=slug)` | 종류 목록일 때만 1번 |
| 뷰 | `catalog/views.py:37` → `:9-13` | `category_nav()` — 종류별 판매 중 상품 수를 annotate로 한 번에 | 1번 |
| 템플릿 | `templates/catalog/product_list.html:5` | `{{ products\|length }}` — 여기서 목록 쿼리가 실행되고 결과가 캐시된다. 17행 `for`는 그 결과를 다시 쓴다 | (위 1번에 포함) |
| 템플릿 | `product_list.html:20` | `product.category.name` — 종류를 함께 읽어 오지 않았으므로 **상품마다** 종류를 읽는다 | 상품마다 1번 |
| 템플릿 → 모델 | `product_list.html:23` → `catalog/models.py:52-57` `ingredient_names` | `self.ingredients.order_by("name")` | 상품마다 1번 |
| 템플릿 → 모델 | `product_list.html:24` → `models.py:60-63` `stock_total` | `self.stocks.filter(store__is_open=True).aggregate(Sum)` (`with`로 한 번만 부른다) | 상품마다 1번 |
| 템플릿 → 모델 | `product_list.html:27` → `models.py:66-72` `rating_summary` | `self.reviews.filter(is_hidden=False).aggregate(Sum, Count)` — **한 줄에서 두 번** 부른다(`class` 조건의 `{% if %}`와 칸 내용). 속성(`@property`)이라 결과를 기억하지 않는다 | 상품마다 2번 |

- 회원가 칸(`product_list.html:22`)은 `product.price`와 설정값으로만 계산해서 쿼리가 나가지 않는다(`catalog/context_processors.py`, `catalog/templatetags/member.py`). 아래 계산이 잰 숫자와 정확히 맞는 것이 그 근거다.

## 2. 계산한 쿼리 수와 잰 숫자

상품 1개당 5번 = 종류 1 + 재료 1 + 재고 1 + 별점 2.

| 화면 | 고정 쿼리 | 식 | 계산 | 잰 숫자(`measure.py 1 --label repro`) | 맞나 |
|---|---|---|---|---|---|
| 케이크 (20개) | 3 (종류 찾기 · 종류 필터 · 목록) | 3 + 5 × 20 | 103 | 103 | 맞다 |
| 식빵·하드빵 (120개) | 3 | 3 + 5 × 120 | 603 | 603 | 맞다 |
| 전체 (600개) | 2 (종류 필터 · 목록) | 2 + 5 × 600 | 3,002 | 3,002 | 맞다 |

→ **원인: 목록 쿼리가 줄마다 필요한 값(종류 · 재료 · 재고 · 별점)을 함께 읽어 오지 않아서, 템플릿이 줄을 그릴 때마다 모델 속성이 쿼리를 따로 낸다(N+1 쿼리). 별점은 한 줄에서 두 번 불려 두 번 나간다.** 그래서 쿼리 수와 시간이 상품 수에 비례한다.

## 3. 고칠 방법 두 가지

공통으로 지킬 것: R1~R7과 제약 1 · 2(페이지 나누기 금지, 화면 저장 금지).

| | 방법 A — 뷰에서 한꺼번에 읽고, 모델 속성이 미리 읽은 값을 쓰게 한다 | 방법 B — 뷰가 줄마다 보일 값을 새 이름으로 만들고, 템플릿이 그 이름을 읽게 한다 |
|---|---|---|
| 하는 일 | 뷰: `select_related("category")`, 재료를 이름순으로 미리 읽어 오기(`Prefetch(..., queryset=Ingredient.objects.order_by("name"))`), 영업 매장 재고 합과 보이는 리뷰의 합 · 수를 서브쿼리 annotate로. 모델: 세 속성이 미리 읽은 값이 있으면 그것으로 계산하고, 없으면 지금처럼 쿼리한다 | 뷰: A와 같이 읽어 온 뒤, 재료 문구 · 재고 · 별점 문구를 새 이름으로 줄마다 만든다. 템플릿: 23 · 24 · 27행이 새 이름을 읽는다 |
| 바꿀 파일 | `catalog/views.py` · `catalog/models.py` (2개) | `catalog/views.py` · `templates/catalog/product_list.html` (2개) — 단, R3 「외 N개」와 R5 반올림 규칙을 뷰에 **한 벌 더** 써야 한다. 규칙을 한 곳에 두려면 `catalog/models.py`까지 3개 |
| 규칙 계산이 있는 곳 | 모델 한 곳 그대로(R3 · R5의 계산 코드는 바뀌지 않고, 값을 어디서 읽어 오는지만 바뀐다) | 뷰와 모델 두 곳(상세는 여전히 모델의 `rating_summary`) → 둘이 어긋날 수 있다 |
| 템플릿 | 그대로 | 바뀐다 |
| 상품 상세 | 미리 읽은 값이 없는 경로로 지금처럼 동작한다. 같은 속성을 쓰므로 **영향 범위에 든다** | 바뀌지 않는다 |
| 예상 쿼리 수(추측) | 전체 3번(종류 필터 · 목록 · 재료), 종류 목록 4번 — 상품 수와 무관 | A와 같다 |

**추천: 방법 A.** 화면에 보이는 값을 만드는 규칙 코드를 한 곳(모델)에 그대로 두고, 템플릿을 건드리지 않으며, 파일 2개만 바꾼다. 방법 B는 파일 수가 같아도 R3 · R5 규칙을 뷰에 한 벌 더 쓰게 되고, 그러지 않으려면 파일이 3개가 된다.

버린 방법:
- 모델의 기본 매니저가 늘 미리 읽게 하기(`models.py`만 바꿈) — 상세 · 장바구니 · 주문 · 예약(`reservations/views.py:21`)까지 모든 상품 쿼리가 무거워지고 영향 범위가 앱 전체로 넓어진다.
- 페이지 나누기 · 화면 캐시 — 제약 1 · 2 위반.

고칠 때 빠지기 쉬운 함정(뮤테이션 목록 `harness/problems/p1_product_list.py`과도 맞는다):
- 재고와 리뷰를 **한 쿼리에서 JOIN해 합계를 내면** 재고 합이 리뷰 수만큼 부풀려진다(R4가 깨진다). 재고 합 · 리뷰 합 · 리뷰 수는 각각 서브쿼리로 따로 구한다.
- 재료를 미리 읽어 올 때 **이름순 정렬을 빠뜨리면** 넣은 순서로 보인다(R3).
- 별점은 `ROUND_HALF_UP`을 그대로 써야 한다(R5, 4.25 → 4.3). Python `round`나 DB의 평균 반올림으로 바꾸지 않는다.
- 숨김 리뷰를 빼는 조건 · 휴업 매장을 빼는 조건을 서브쿼리에서도 그대로 둔다(R4 · R5).
- 결과를 저장해 두지 않는다 — 요청마다 새로 읽는다(R7, 제약 2).

## 4. 영향 범위 (방법 A)

바꿀 코드마다 쓰는 곳을 검색했다(`ingredient_names` · `stock_total` · `rating_summary` · `product_list`, `tests/` 제외).

| 바꿀 코드 | 쓰는 곳 | 영향을 받는 기능 |
|---|---|---|
| `catalog/views.py:product_list` | `catalog/urls.py:9`, `product_list.html` 전체 | 판매 중인 상품만 보임(R1), 순서(R2), 상품명 링크(R6), 종류 칸의 종류 이름(새 기능), 제목 옆 상품 수 「N개」(새 기능), 종류 고르기 `?category=`로 그 종류만 보임(새 기능) |
| `catalog/models.py:Product.ingredient_names` | `product_list.html:23` (그 밖에 없음) | 목록의 주요 재료 칸(R3) |
| `catalog/models.py:Product.stock_total` | `product_list.html:24-25` (그 밖에 없음) | 목록의 재고 칸과 「품절」(R4), 재고 변경이 바로 보임(R7) |
| `catalog/models.py:Product.rating_summary` | `product_list.html:27`, `product_detail.html:21` | 목록의 별점 칸(R5), 리뷰 변경이 바로 보임(R7), **상품 상세 리뷰 머리의 별점(R5 — 규칙은 같지만 목록과 다른 화면이라 따로 지켜야 한다)** |

- 영향을 받지 않는 것: 상세의 재료 · 재고 목록(`catalog/shop_views.py:24-25`가 직접 쿼리), 회원가 칸(문제 2), 예약 화면(`reservations/views.py:21`은 자기 쿼리를 쓴다), 홈의 종류 필터(`category_nav`는 바꾸지 않는다).
- `notes/keep-1.md`에는 지금 「재고가 없으면 「품절」로 보인다」 한 줄만 있다. 위 기능들(특히 상품 상세의 별점 · 종류 칸 · 상품 수 · 종류 고르기)이 체크리스트에 없다.
