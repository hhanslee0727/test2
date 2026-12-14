# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

- 근거: `docs/request-2.md` · `docs/rules-2.md` · `harness/CONTRACT-2.md` · 직접 읽은 코드 · `harness\measure.py 2 --label repro` 출력. 이번에는 코드를 고치지 않았다.
- 정가는 정수다(`catalog/models.py:44` PositiveIntegerField). 설정은 `bakery/settings.py:69` `MEMBER_DISCOUNT_RATES = {"basic": 0, "gold": 10}`.

## 1. 코드 따라가기

| 화면(주소) | 위치 | 하는 일 | 관련 동작 |
|---|---|---|---|
| 상세 `/products/<slug>/` | `catalog/shop_views.py:14-28` | 등급을 세션에서 읽고 회원가를 계산해 컨텍스트에 넣는다 | 17: `settings.MEMBER_DISCOUNT_RATES[tier]` 읽기 · 18: `price*(100-rate)//100` · 19: `discounted - discounted%10`(버림) |
| 상세 템플릿 | `templates/catalog/product_detail.html:9` | `member_price`를 `won`으로 보여 준다(`show_member_price`일 때) | 계산 없음 |
| 목록 `/products/` | `templates/catalog/product_list.html:22` → `catalog/templatetags/member.py:13-18` | 필터 `member_price`가 행마다 회원가를 계산 | 16 설정 읽기 · 17-18 상세와 같은 식을 따로 한 번 더 적음 |
| 장바구니 `/cart/` | `catalog/shop_views.py:59-75` | 줄마다 단가 계산, 합계 = 줄 금액의 합 | 68-70: 골드면 `int(Decimal(price*0.9).quantize(Decimal("1E1"), ROUND_HALF_UP))` (설정을 읽지 않고 0.9 직접 · 10원 단위 반올림) |
| 장바구니 템플릿 | `templates/catalog/cart.html:13,15` | `line.unit_price` · `line.line_total` 출력 | 계산 없음 |
| 주문 `POST /order/` | `catalog/shop_views.py:78-101` | 주문과 줄을 저장하고 장바구니를 비운 뒤 완료 화면으로 이동 | 91-92: 골드면 `int(price*0.9)//10*10` (설정 없이 0.9 직접 · 버림). 95-98: 줄 금액 · 합계 저장. 100: 장바구니 비움 |
| 주문 완료 `/order/<번호>/` | `catalog/shop_views.py:104-106` → `templates/catalog/order_complete.html:12,14` | 저장된 `unit_price` · `line_total`을 그대로 보여 줌 | 계산하지 않는다. 주문 금액은 `order_create`(92)가 정한다 |
| 헤더 배너(모든 화면) | `templates/base.html:57`이 `partials/header_extra.html`을 include → `header_extra.html:11` | 골드면 배너 span | 「골드 회원 10% 할인」 문구를 템플릿에 직접 적음 |
| 컨텍스트 | `catalog/context_processors.py:6-13` (`bakery/settings.py:43`에 등록) | 모든 화면에 `member_tier` · `member_tier_label` · `show_member_price` · `cart_count` 전달 | 할인율은 넘기지 않는다 → 배너가 숫자를 알 방법이 없어 직접 적은 것 |

## 2. 계산과 잰 숫자 대조 (정가 4,350 · 골드 · 2개)

| 화면 | 코드가 계산하는 식 | 계산값 | 잰 값(measure repro) | 일치 |
|---|---|---|---|---|
| 상세 | 4350*(100-10)//100 = 3915 → 3915-5 | 3,910 | 3,910원 | O |
| 목록 | 위와 같은 식 (member.py:17-18) | 3,910 | 3,910원 | O |
| 장바구니 단가 | 4350*0.9 = 3915.0 → `Decimal(3915.0).quantize(Decimal("1E1"), ROUND_HALF_UP)`: 일의 자리를 반올림, 일의 자리 5는 올림 | 3,920 | 3,920원 | O |
| 장바구니 합계 | 3,920 × 2 | 7,840 | 7,840원 | O |
| 주문(저장) | `int(3915.0)//10*10` = 3910, 줄 금액 3,910×2 | 7,820 | 7,820원 | O |
| 배너 | 템플릿에 직접 적은 글 | 「골드 회원 10% 할인」 | 같음 | O |
| 15%로 덮어쓰기 | 목록 · 상세만 설정을 읽음 → 4350×85//100=3697 → 3,690. 장바구니는 4350×0.9 → 3,920. 주문은 3,910. 배너는 10% 그대로 | — | 설정 반영 2/5: 목록 O · 상세 O · 장바구니 X(3,920) · 주문 X(3,910) · 배너 X | O |

- 같은 3,915가 상세 · 주문에서는 3,910(버림), 장바구니에서는 3,920(반올림)이 되는 것이 고객 문의의 3,910 / 3,920 / 7,840 / 7,820을 그대로 설명한다. 모든 화면에서 맞는 후보는 이것뿐이다.
- 원인에서 뺀 것: `product_detail.html` · `cart.html` · `order_complete.html` · `product_list.html`은 값을 출력만 하고 계산하지 않는다. `set_tier`(shop_views.py:32-37) · `cart_add`는 등급 · 수량만 저장한다. `bakery/settings.py:69`의 설정 값 10은 운영팀 몫이고 틀리지 않았다(제약 3). `won` 필터는 형식만 만든다(제약 4).
- 직접 실행으로 확인: 목록 · 상세 · 장바구니 · 주문 · 배너 값과 15% 덮어쓰기 결과(`harness\measure.py 2 --label repro`, 저장 `harness/results/2/measure-repro.json`).

## 3. 원인

같은 규칙(P2 골드 회원가 = 정가×(100−할인율)÷100, 10원 미만 버림)이 상세(shop_views.py:17-19)와 목록 필터(member.py:16-18)에 복사되어 있고, 장바구니(70)와 주문(92)은 설정을 읽지 않고 0.9를 직접 적었다. 장바구니만 반올림이라 3,915가 3,920이 된다. 배너(header_extra.html:11)는 「10%」를 직접 적었다. 규칙 · 설정을 읽는 일을 한 곳에서 하는 함수가 없다.

## 4. 고칠 방법 두 가지

| | A. 곳마다 고친다 | B. 계산 함수 하나로 모은다(추천) |
|---|---|---|
| 내용 | 장바구니 · 주문 식을 상세와 같게 고치고, 배너가 설정을 읽게 한다 | `catalog/pricing.py`에 `member_price(price, tier)` · `discount_rate(tier)`를 두고 상세 · 목록 필터 · 장바구니 · 주문 · 컨텍스트(배너)가 모두 부른다 |
| 바꿀 파일 수 | 4개(shop_views · 배너용 컨텍스트 · header_extra · 필요 시 member) | 5개(pricing 새 파일 + 4개) |
| 규칙 계산 코드 | 상세 · 목록 · 장바구니 · 주문에 같은 식 4번 | `pricing.py` 한 곳 |
| 화면 값 | 같음 | 같음(상세 · 목록 3,910 유지, 장바구니 3,910 / 7,820, 주문 7,820) |
| 제약 | 제약 2(화면 코드에 끝자리 규칙 직접 적지 않기)에 걸린다: 뷰에 버림 식이 남는다 | 제약 1~4 충족. 설정 참조가 `pricing.py` 1곳, 하드코딩 0곳(G2) |
| 고친 뒤 기대(추측) | 15%: 3,690원 | 15%: 3,690원 · 배너 「골드 회원 15% 할인」 |

추천 B. 완료 조건(설정 한 곳만 바꾸면 다섯 화면이 따라간다)과 제약 2가 계산을 한 곳에 모으는 구조를 요구한다.

## 5. 함정 (`harness\mutate.py --list`의 문제 2 뮤테이션)

- 고치기 전에만 잡는 것: `round-not-floor`(반올림, 3,915→3,920), `basic-gets-discount`(일반 등급에 할인), `cart-ignores-quantity`(수량 안 곱함), `banner-wrong-rate`(배너 5%). 각각 P2 · P1 · P3 · P4 테스트가 잡아야 한다. 일반 등급은 할인율 0이고 `pricing.py`에서 정가 그대로 나와야 한다(P1).
- 고친 뒤에만 잡는 것(G2): `extra-literal`(shop_views.py 끝에 `0.9` 추가) · `second-setting-read`(shop_views.py에 `settings.MEMBER_DISCOUNT_RATES` 또 참조). 이 두 개는 `shop_views.py` 끝에 코드를 덧붙이므로 수정 뒤에도 그 파일이 있어야 한다. 앱 코드 전체에서 설정 참조는 `pricing.py` 한 곳이어야 한다(shop_views.py:17과 member.py:16의 직접 읽기 제거). 하드코딩 검사는 `catalog/**/*.py`(주석 `#` 이후는 제외, 독스트링은 제외 안 됨) · `templates/**/*.html`(주석 포함)에서 `0.9`와 `10%`를 찾는다. 그래서 새 코드에 「10%」 같은 문구를 독스트링 · HTML 주석으로 남기면 안 되고, shop_views.py:69의 낡은 주석 「골드 회원 10% 할인」은 옛 식과 함께 지운다.
- 계산은 정수로 한다(`price*(100-rate)//100`, `-%10`). 부동소수(`*0.85`)나 `Decimal`에 맡기지 않는다. 15%에서 4350×0.85=3697.5라 반올림이면 3,700이고 버림이면 3,690이어야 한다.
- 배너: 템플릿에 `%`와 변수만 있어야 한다(`{{ discount_rate }}% 할인`). 문구 「골드 회원」 · 「% 할인」은 그대로 둔다(제약 4). `context_processors.member`가 넘기는 값을 바꾸므로 모든 화면이 영향을 받는다(공용 코드).
- 알 수 없는 등급 키: `MEMBER_DISCOUNT_RATES[tier]`는 `basic` · `gold`만 있다. 세션 값은 `set_tier`(shop_views.py:35)가 `TIERS`만 저장하므로 정상 흐름에서 KeyError는 나지 않는다.
- 제약 3: `bakery/settings.py`의 10을 바꾸지 않는다(테스트 안에서는 `override_settings`만).

## 6. 범위 · 영향 범위

| 구분 | 내용 |
|---|---|
| 바꿀 파일 | `catalog/pricing.py`(새 파일) · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html` |
| 건드리지 않을 파일 | `bakery/settings.py`(제약 3) · `catalog/views.py` · `catalog/models.py` · `templates/catalog/`의 화면 템플릿 4개와 `templates/base.html`(제약 4: 화면 구성) · `catalog/urls.py` · `reservations/` · seed · `bakery/diagnostics.py` · `harness/` · `docs/` · `catalog/tests/`의 제공 도구 |
| 함께 영향받는 화면 | 목록 골드 회원가 칸 · 상세 회원가 · 장바구니 단가/줄/합계 · 주문 완료 금액과 저장되는 결제액 · 모든 화면 헤더 배너 |

- `member_price` 필터는 `product_list.html:22`에서 이름으로 부르므로 필터 이름을 유지하면 목록 템플릿을 고치지 않는다.
- 같은 규칙 · 같은 코드를 쓰는 곳 검색 결과: `member_price`(필터) 사용처는 `product_list.html:22` 하나. `context_processors.member`는 `bakery/settings.py:43`에서 모든 요청에 적용. `header_extra.html`은 `base.html:57` 한 곳이 include(모든 화면).

## 7. 할인율을 15%로 바꾸려면 지금 코드로 몇 곳을 고치나

측정 출력: 「15%로 바꿀 곳 4곳 (설정 1 + 설정을 반영하지 않는 화면 3)」.

| # | 위치 | 구분 | 비고 |
|---|---|---|---|
| 1 | `bakery/settings.py:69` | 설정 | 운영팀이 바꾸는 곳(제약 3, 개발에서는 바꾸지 않음) |
| 2 | `catalog/shop_views.py:70` | 화면 코드(뷰) | `0.9` 직접 적음 + 반올림 |
| 3 | `catalog/shop_views.py:92` | 화면 코드(뷰) | `0.9` 직접 적음 |
| 4 | `templates/partials/header_extra.html:11` | 템플릿 문구 | 「골드 회원 10% 할인」 |

- 상세(17)와 목록 필터(member.py:16)는 설정을 읽으므로 따로 고칠 필요 없다. 세지 않은 것: 낡은 주석 `shop_views.py:69` · `:92`(글만 바뀜), 제공 도구 `catalog/tests/pricing_flow.py:9`의 예시 값, `harness/problems/p2_member_price.py`의 15% 기대값. 고친 뒤에는 1곳(설정)만 남아야 한다.

## 8. 영향을 받는 기능과 지킬 기능 후보

`notes/keep-2.md`에는 예시 한 줄(일반 등급 정가 / 골드 3,910)만 있다. 다음이 없다.

1. 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다(P2) — 경계: 4,350 → 3,910 · 5,000 → 4,500 · 2,990 → 2,690.
2. 줄 금액은 단가×수량, 합계는 줄 금액의 합(P3, 3,910×2=7,820).
3. 헤더 배너의 할인율은 실제 적용 할인율과 같다(P4).
4. 새 기능(검증 기준 표에 번호 없음): 목록의 회원가 칸이 골드일 때만 보인다 · 주문하면 주문이 저장되고 장바구니가 비워진다 · 헤더의 등급 선택 상자(`header_extra.html` · `context_processors.py`를 고치므로 영향).

## 9. 추측

- 목록 · 상세 · 장바구니 · 주문 · 배너와 15% 덮어쓰기는 `measure.py 2 --label repro` 출력으로 확인했다. 고친 뒤 15% 값(3,690원, 배너 15%)은 규칙 계산이며 실행 전이다(추측).
- `catalog/urls.py`가 뷰를 한 곳씩 연결한다는 것은 줄 번호까지 열어 보지 않았다(추측).
