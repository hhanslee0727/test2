# 기능 · 코드 · 테스트 매핑

고친 파일에서 다시 돌릴 테스트를 바로 찾는 표다. 기능 ID ↔ 코드 ↔ 테스트를 한 줄로 잇는다.

- 쓰는 사람: 담당 서브에이전트가 아니라 메인 대화가 두 담당의 보고를 받아 한 번에 적는다(CLAUDE.md 「공통 규칙」).
- 읽는 곳: 선별 규칙(CLAUDE.md 「공통 규칙」)이 바뀐 파일을 이 표에서 찾는다. ID 형식과 매핑은 `manage.py test catalog.tests.test_2_ids reservations.tests.test_3_ids`가 검사한다.
- 테스트 칸에 여러 개면 `<br>`로 나눈다. 테스트 칸이 비어 있으면 테스트 전 기능이다.
- 코드 칸의 `(공용)` = 모든 화면이 실행하는 코드다. 아래 「공용 코드」 절을 본다.
- 문제 1 행은 baseline-1 뒤라 테스트 주석에 ID를 붙이지 못했다. 그래서 「매핑만 검사」한다(매핑의 테스트 이름이 테스트 파일에 있는지만 본다). 문제 2 · 3 테스트는 주석의 ID도 이 표와 맞춘다.

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | `catalog/views.py:product_list` · `templates/catalog/product_list.html` | T-CATALOG-001-FUNC-001 → `test_r1_only_active_products_listed`<br>T-CATALOG-001-FUNC-002 → `test_r1_row_count_matches_active_products`<br>T-CATALOG-001-FUNC-003 → `test_r1_category_filter_shows_only_that_category` | R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | `catalog/views.py:product_list` · `templates/catalog/product_list.html` | T-CATALOG-002-FUNC-001 → `test_r2_order_by_category_then_name` | R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | `catalog/models.py:Product.ingredient_names` · `templates/catalog/product_list.html` | T-CATALOG-003-FUNC-001 → `test_r3_ingredients_sorted_and_limited` | R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | `catalog/models.py:Product.stock_total` · `templates/catalog/product_list.html` | T-CATALOG-004-FUNC-001 → `test_r4_stock_open_stores_only` | R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다(목록 · 상세) | `catalog/models.py:Product.rating_summary` · `templates/catalog/product_list.html` · `catalog/shop_views.py:product_detail` · `templates/catalog/product_detail.html` | T-CATALOG-005-FUNC-001 → `test_r5_rating_in_list`<br>T-CATALOG-005-FUNC-002 → `test_r5_rating_in_detail` | R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | `templates/catalog/product_list.html` | T-CATALOG-006-FUNC-001 → `test_r6_name_links_to_detail` | R6 |
| F-CATALOG-007 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | `catalog/models.py:Product.stock_total` · `catalog/models.py:Product.rating_summary` | T-CATALOG-007-FUNC-001 → `test_r7_stock_change_shows_next_request`<br>T-CATALOG-007-FUNC-002 → `test_r7_review_change_shows_next_request` | R7 |
| F-CATALOG-008 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | `catalog/views.py:product_list` · `catalog/views.py:_with_list_values` · `catalog/models.py:Product` | T-CATALOG-008-PERF-001 → `test_g1_query_count_independent_of_products` | G1 |
| F-COMMON-001 | 모든 화면이 열린다(메뉴 · 상품 목록 · 종류 · 상세) | `templates/base.html`(공용) · `catalog/urls.py`(공용) · `bakery/urls.py`(공용) | T-COMMON-001-FUNC-001 → `test_pages_open` | — |
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | `catalog/pricing.py:member_price` · `catalog/shop_views.py:product_detail` · `catalog/templatetags/member.py:member_price` · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` | T-PRICING-001-FUNC-001 → `test_p1_basic_sees_list_price_on_every_screen` | P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | `catalog/pricing.py:member_price` · `catalog/shop_views.py:product_detail` · `catalog/templatetags/member.py:member_price` · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` | T-PRICING-002-FUNC-001 → `test_p2_gold_price_floors_to_10_won` | P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `templates/catalog/cart.html` · `templates/catalog/order_complete.html` | T-PRICING-003-FUNC-001 → `test_p3_line_is_unit_times_quantity_and_total_is_sum` | P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | `catalog/pricing.py:discount_rate` · `catalog/context_processors.py:member`(공용) · `templates/partials/header_extra.html`(공용) · `templates/base.html`(공용) | T-PRICING-004-FUNC-001 → `test_p4_banner_rate_matches_applied_rate` | P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | `catalog/pricing.py:member_price` · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `catalog/shop_views.py:product_detail` | T-PRICING-005-REG-001 → `test_c1_cart_unit_price_equals_detail_member_price` | C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | `catalog/pricing.py` · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py`(공용) · `templates/partials/header_extra.html`(공용) | T-PRICING-006-REG-001 → `test_g1_follow_rate_setting_on_five_screens` | G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | `catalog/pricing.py` · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py`(공용) · `templates/partials/header_extra.html`(공용) · `bakery/settings.py`(공용) | T-PRICING-007-REG-001 → `test_g2_rate_read_from_one_setting_no_hardcode` | G2 |
| F-PRICING-008 | 상품 목록의 회원가 칸은 골드일 때만 보인다(새 기능) | `catalog/templatetags/member.py:member_price` · `templates/catalog/product_list.html` | T-PRICING-008-FUNC-001 → `test_p2_list_member_price_column_only_for_gold` | — |
| F-PRICING-009 | 주문하면 주문이 저장되고 장바구니가 비워진다(새 기능) | `catalog/shop_views.py:order_create` · `templates/catalog/order_complete.html` | T-PRICING-009-INT-001 → `test_p3_order_saved_and_cart_emptied` | — |
| F-PRICING-010 | 헤더의 등급 선택 상자로 등급을 바꾸면 그 등급으로 화면이 보인다(새 기능) | `catalog/shop_views.py:set_tier` · `templates/partials/header_extra.html`(공용) · `catalog/context_processors.py:member`(공용) | T-PRICING-010-INT-001 → `test_p4_tier_select_changes_screen` | — |
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | `reservations/views.py:reservation_new` · `reservations/models.py:Reservation` · `reservations/models.py:Notification` | T-PICKUP-001-FUNC-001 → `test_ok_valid_reservation_saved_with_notification`<br>T-PICKUP-001-FUNC-002 → `test_ok_rejected_reservation_saves_nothing` | OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-002-FUNC-001 → `test_rp2_pickup_time_within_business_hours`<br>T-PICKUP-002-FUNC-002 → `test_rp2_other_store_uses_its_own_hours` | RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-003-FUNC-001 → `test_rp3_pickup_from_two_hours_later` | RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-004-FUNC-001 → `test_rp4_pickup_date_within_seven_days` | RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-005-FUNC-001 → `test_rp5_quantity_one_to_ten` | RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | `reservations/views.py:reservation_new` | T-PICKUP-006-FUNC-001 → `test_rp6_same_time_over_limit_rejected_with_remaining`<br>T-PICKUP-006-FUNC-002 → `test_rp6_default_limit_twenty_when_no_setting`<br>T-PICKUP-006-FUNC-003 → `test_rp6_only_same_store_and_product_counted` | RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | `reservations/views.py:reservation_new` | T-PICKUP-007-FUNC-001 → `test_prio_highest_priority_message_only` | PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-008-REG-001 → `test_c1_closed_weekday_rejected_and_other_days_accepted` | C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | `reservations/views.py:reservation_new` | T-PICKUP-009-REG-001 → `test_c2_daily_limit_counts_all_times_of_the_day` | C2 |
| F-PICKUP-010 | 「예약 현황」 표는 날짜 · 매장 · 상품별 합계와 하루 한도를 보이고, 한도를 넘으면 「한도 초과」로 보인다(새 기능) | `reservations/status.py:daily_status` · `templates/reservations/_status.html` | T-PICKUP-010-FUNC-001 → `test_status_table_shows_totals_limit_and_over`<br>T-PICKUP-010-FUNC-002 → `test_status_table_empty_message` | — |

- 문제 2 · 3 행의 테스트 칸은 3단계(기능 중심 테스트)에서 채웠다. 문제 2의 PRICING 번호는 문제 1에 PRICING이 없어서 `F-PRICING-001`부터 겹치지 않는다. 문제 2 · 3 모두 `catalog/pricing.py`는 아직 없는 새 파일(수정 단계에서 만든다)이다.
- 새 기능(검증 기준 두 표에 없어 검증 기준 번호가 `—`): F-PRICING-008~010(목록 회원가 칸 · 주문 저장 · 등급 선택 상자)과 F-PICKUP-010(예약 현황 표). 이미 매긴 F-PRICING-005~007 · F-PICKUP-008~009의 번호가 밀리지 않게 뒤 번호를 붙였다. 지킬 기능 표에 올릴 때 번호 순서를 다시 정할지는 사람이 정한다.
- F-PICKUP-008의 RP1(휴무 요일)은 지킬 기능 표에 번호가 없고 재현 테스트 C1로 지킨다.

## 공용 코드

모든 화면이 실행하는 코드다. 이 파일이 바뀌면 어느 기능 하나가 아니라 모든 화면이 영향을 받으므로 테스트를 전부 돌린다.

| 파일 | 이유 |
|---|---|
| `templates/base.html` | 모든 화면이 상속하는 기본 틀(메뉴 · 헤더 배너) |
| `templates/partials/header_extra.html` | `base.html:57`이 모든 화면에 포함한다(헤더 배너 · 등급 선택 상자) |
| `catalog/context_processors.py:member` | 모든 화면의 템플릿 문맥에 회원 정보를 넣는다 |
| `bakery/settings.py` | 앱 · 미들웨어 · 템플릿 설정 |
| `bakery/urls.py` · `catalog/urls.py` | 모든 화면의 주소 연결 |
