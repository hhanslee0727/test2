# 문제 3 원인 분석 — 받으면 안 되는 픽업 예약

- 근거: `docs/request-3.md` · `docs/rules-3.md` · `notes/problems.md` 「요청 3」 · `harness/CONTRACT-3.md` 「문제 기록」 · 직접 읽은 코드 · `harness\mutate.py --list`. 코드는 고치지 않았다. 측정 명령은 다시 돌리지 않았고, 아래 계산은 CONTRACT-3 「재현」 표의 잰 값과 대조했다.
- 결론: 증상은 **별개 원인 둘**이다. 둘 다 `reservations/views.py:reservation_new` 안에 있고, 휴무 요일은 요일 번호 기준이 어긋난 것, 하루 한도는 합계를 하루 단위가 아니라 정확히 같은 시각 단위로 센 것이다. 바꿀 파일은 `reservations/views.py` 하나다.

## 1. 코드 따라가기

| 위치 | 하는 일 | 문제와 관련된 동작 |
|---|---|---|
| `bakery/urls.py:5` → `reservations/urls.py:8` | `/reservations/new/` → `views.reservation_new` | 예약 접수의 유일한 입구다. |
| `reservations/views.py:29-39` | 입력 해석: 매장 · 상품 · 수량 · 날짜 · 시각 | `pickup_date`는 사용자가 고른 날짜(`date`)이고 시간대 변환이 없다. |
| `reservations/views.py:41-43` | `now = localtime()`, `pickup_at = make_aware(날짜+시각)` | `TIME_ZONE="Asia/Seoul"`, `USE_TZ=True`(`bakery/settings.py:59,61`)라서 `pickup_at`은 서울 시각이다. |
| `reservations/views.py:47` | RP5 수량 | 이번 문제와 무관하다. |
| `reservations/views.py:49` | RP4 날짜 범위 | 이번 문제와 무관하다. |
| **`reservations/views.py:51`** | RP1 휴무 판단: `int(pickup_date.strftime("%w")) == setting.closed_weekday` | **원인 1.** `%w`는 일=0, 월=1 … 토=6이다. 저장값 `closed_weekday`는 월=0 … 일=6이다(`models.py:9,14`, `seeding.py:11-21`, 업무 규칙 RP1). 두 기준이 다르다. |
| `reservations/views.py:52` | 휴무 안내 문구 | `WEEKDAYS[setting.closed_weekday]`는 저장값을 월=0 기준으로 읽으므로 정상이다. 비교(51줄)만 어긋나 있다. |
| `reservations/views.py:54-59` | RP2 영업시간 | 이번 문제와 무관하다. |
| `reservations/views.py:60-61` | RP3 2시간 | 이번 문제와 무관하다. |
| `reservations/views.py:63-64` | 매장 · 상품 하루 한도 조회(없으면 기본 20) | 정상이다. |
| **`reservations/views.py:65-68`** | 이미 예약된 합계: `Reservation.objects.filter(store, product, pickup_at=pickup_at).aggregate(Sum)` | **원인 2.** `pickup_at=` 등호 조건이라 시각이 정확히 같은 예약만 더한다. 같은 날 다른 시각은 합계에 들어가지 않는다. |
| `reservations/views.py:69-70` | `already + quantity > daily_limit`이면 거절, 남은 수량 안내 | 비교식과 문구는 맞다. 입력인 `already`가 틀릴 뿐이다. |
| `reservations/views.py:72-84` | 거절이면 저장 없이 화면, 성공이면 예약 1 + 알림 1 저장 | 제약 2. 이번 문제와 무관하다. |
| `reservations/status.py:15-40` | 「예약 현황」 표(표시 전용) | 이미 `timezone.localtime(...).date()`로 날짜별로 더하고(25-26줄) 요일 라벨은 `pickup_date.weekday()`(30줄, 월=0)를 쓴다. 판단에는 쓰이지 않으므로 원인이 아니다. 같은 앱 안에서 올바른 기준과 단위가 이미 쓰이고 있다는 근거다. |
| `reservations/models.py:16-18` | `PickupSetting.label` | `'월화수목금토일'[closed_weekday]`. 월=0 기준이라 정상이다. |

## 2. 세 증상 계산과 대조

공통 조건: 본점 `closed_weekday=0`(월요일 휴무), 호두 깜빠뉴 한도 12, 지금 2026-12-01(화) 14:00.

| 증상 | 입력 | 코드 계산 | 결과 | 재현 표와 |
|---|---|---|---|---|
| (1) 월요일 예약이 받아진다 | 12-07(월) 11:00 | `%w`=1, `1==0`? 아니오 → 51줄 통과. 이후 RP2 통과(11:00), RP3 통과, 한도 `0+2<=12` | 「예약 완료: P00001」 | 일치 |
| (2) 일요일이 월요일 휴무로 거절된다 | 12-06(일) 11:00 | `%w`=0, `0==0`? 예 → 52줄: `WEEKDAYS[0]`=월 → 「선택한 날(월요일)은 본점 휴무일입니다.」 | 일요일이 월요일 휴무 문구로 거절된다 | 일치 |
| (3) 시각만 바꾸면 한도를 넘게 받는다 | 12-02 11:00에 10개가 있고, 12:00에 3개 | 66줄 `pickup_at=12-02 12:00` → `already=0`, `0+3>12`? 아니오 → 통과 | 「예약 완료: P00002」(합계 13 > 12) | 일치 |
| (3-b) 한도를 딱 채움 | 11:00에 10개, 12:00에 2개 | `already=0`, `0+2<=12` | 예약 완료 | 일치. 맞는 것은 판정이 맞아서가 아니라 `already=0`이어서다(추측) |
| (3-c) 다른 날 예약 | 12-03 11:00에 10개, 12-02 12:00에 10개 | `already=0`, `0+10<=12` | 예약 완료 | 일치. 마찬가지로 우연히 맞는다(추측) |

- 증상 (3)의 「20개」: 같은 매장 · 상품이 시각만 다르면 `already`는 늘 0이다. 그래서 한 번에 최대 10개(RP5)씩 시각을 바꿔 가며 쌓으면 합계가 한도 12를 넘어 20개까지 쌓인다. 같은 시각(예: 11:00 두 번)이면 66줄이 합산하므로 거절된다.
- 요일 번호 규칙: Python `weekday()`는 월=0 … 일=6이고 `strftime("%w")`는 일=0 … 토=6이다. 저장값과 규칙은 월=0 기준이라서, 일요일은 `%w`가 0이어서 월요일 휴무와 같다고 판정되고, 월요일은 `%w`가 1이어서 `closed_weekday=0`과 안 맞아 통과한다.
- 다른 매장도 같이 어긋난다(`seeding.py:11-21`, 코드로 계산한 값이며 화면 측정은 아니다):

| 매장 | `closed_weekday` | 실제 휴무 요일(규칙) | `%w`가 같아 거절되는 요일 | 결과 |
|---|---|---|---|---|
| 서초 · 분당 · 수원 · 인천 | 0 | 월 | 일 | 월 휴무가 안 걸리고 일이 걸린다 |
| 강남점 | 6(일) | 일 | `%w=6`인 토 | 일요일을 받고 토요일을 거절한다 |
| 판교점 | 1(화) | 화 | `%w=1`인 월 | 화요일을 받고 월요일을 거절한다 |
| 일산점 | 2(수) | 수 | `%w=2`인 화 | 수요일을 받고 화요일을 거절한다 |

모든 매장에서 하루씩 어긋난다. 문구의 요일은 저장값대로 정상으로 나온다.

## 3. 한 원인인가, 별개인가: 별개 원인 둘이다

- 입력이 다르다. RP1은 `pickup_date` 날짜의 요일 번호와 `setting.closed_weekday`(51줄)를 쓴다. RP6은 `store` · `product` · `pickup_at` 시각(66줄)과 한도(64줄)를 쓴다. 공유하는 변수나 함수가 없다.
- 코드 위치가 다르다. 51줄과 65-68줄이고 `elif` 사슬의 서로 다른 가지다. 같은 함수와 같은 파일에 있을 뿐이다.
- 하나를 고쳐도 다른 하나는 안 고쳐진다. 51줄을 `weekday()`로 고치면 C1은 통과해도 시각이 다른 예약 합산(C2)은 그대로 실패한다. 반대로 66줄을 하루 단위로 고쳐도 휴무 판정은 그대로다. 이것은 코드 읽기에서 나온 결론이고 실행으로 확인한 것은 아니다(추측).
- 원인 후보에서 뺀 것: 안내 문구(52, 70줄)는 비교가 맞고 문구가 저장값을 읽는 것이라 원인이 아니다. 시간대는 `pickup_date`가 사용자 입력 날짜 그대로라 RP1에 영향이 없다. `status.py`는 표시 전용이다.

## 4. 고칠 방법 두 가지 비교

| | A. `views.py`에서 두 줄만 고친다(추천) | B. 규칙 계산을 모델 메서드로 옮긴다(`PickupSetting.is_closed(date)`, `Reservation` 하루 합계 헬퍼) |
|---|---|---|
| 바꿀 파일 | 1개 `reservations/views.py` | 2개 이상 `reservations/views.py`, `reservations/models.py`(메서드만이면 마이그레이션이 필요 없을 것으로 추측) |
| 규칙 계산 위치 | 지금처럼 `reservation_new` 한 곳 | 메서드로 분리돼 두 곳(호출 + 정의)이 된다. `status.py`와 합칠 수도 있으나 범위가 커진다 |
| 화면 값 | 문구 · 순서 · 저장 그대로 | 그대로 |
| 영향 | 같은 함수 안에서 닫힘 | 모델 메서드는 다른 곳에서도 재사용될 수 있어 범위가 늘어난다 |

- 추천은 A다. RP1은 비교식 한 줄을 `pickup_date.weekday()`로, RP6은 합계 조건을 `pickup_at=` 대신 서울 시각 기준 같은 날로 바꾸는 것이다. 제약 1(우선순위 순서)과 제약 3(문구)을 건드리지 않고 `elif` 사슬 안의 같은 자리에서 고쳐진다. B는 `views.py`와 `models.py` 두 파일이 바뀌고 요청 범위(완료 조건)를 넘어서 버렸다.
- 고친 뒤 기대값(추측): E2 월요일은 휴무 안내로 거절, E3 일요일은 예약 완료, E8은 「남은 수량 2개」로 거절, E9는 예약 완료.

## 5. 함정

`mutate.py --list` 문제 3 뮤테이션 6개가 모두 `reservations/views.py`를 대상으로 한다. 고쳐도 지켜야 할 것이다.

- `no-lead-time`: RP3 줄을 빼먹으면 안 된다. 찾는 문자열은 `elif pickup_at < now + datetime.timedelta(hours=settings.RESERVATION_LEAD_HOURS):`다.
- `closing-boundary`: `pickup_time > last_pickup`(19:30 포함)을 그대로 둔다.
- `max-days-boundary`: 7일째 포함. 찾는 문자열은 `pickup_date > now.date() + datetime.timedelta(days=settings.RESERVATION_MAX_DAYS)`다.
- `quantity-max-boundary`: `quantity > settings.RESERVATION_MAX_QUANTITY`를 그대로 둔다.
- `capacity-exact-boundary`: 한도를 딱 채우는 경우를 받아야 한다. 비교식은 `if already + quantity > daily_limit:` 글자 그대로 둬야 한다. 이 줄이 달라지면 뮤테이션이 「적용할 수 없음」으로 나와 세지 않는다.
- `no-notification`: 알림 저장 `Notification.objects.create(` 유지. 이 문자열도 그대로 둔다.
- `[범위]`는 `harness/problems/p3_pickup.py:15`의 `APP_CODE=["reservations/views.py"]` 기준이다.
- 다른 함정:
  - `%w` → `weekday()` 대신 `isoweekday()`(월=1)나 `%u`를 쓰면 같은 오류가 반복된다. 월=0 기준 `weekday()`가 맞다.
  - 합계의 「날짜」는 서울 시각이어야 한다. UTC 날짜로 묶으면 안 된다(`status.py:19-20` 주석: 08:00 서울 예약은 UTC로 전날이다). 같은 날 범위는 `pickup_date`를 서울 시각으로 자정~다음 자정(반열린 구간)으로 두거나 서울 시각 `__date` 조회로 한다.
  - 거절 안내의 `max(daily_limit - already, 0)`은 새 `already`(그날 합계) 기준으로 나와야 「남은 수량 2개」가 된다.
  - 요일 테스트를 맞추려고 `closed_weekday == 1` 식으로 값을 바꾸거나 매장 이름으로 분기하지 않는다. 모든 매장에 맞는 일반 코드여야 한다.
  - 매장 · 상품이 같은 예약만 합친다. 다른 매장 · 다른 상품이나 다른 날 예약은 합계에 넣지 않는다(3-c 경우).

## 6. 영향 범위

- `reservation_new`는 `/reservations/new/` POST에서만 실행된다(`reservations/urls.py:8`). 이 함수를 쓰는 다른 화면은 없다.
- 영향받는 화면: 픽업 예약 접수 결과(예약 완료 · 거절 안내), 예약 후 화면 아래 「예약 현황」 표(저장된 예약 수가 달라지므로 값이 바뀔 수 있음. 코드는 그대로 `status.py:daily_status` 재사용).
- 안 바뀌는 것: 다른 문제의 파일, 상품 목록 · 회원가. 고칠 파일 밖에서는 `reservations/status.py` · `models.py` · `seeding.py` · 템플릿이 그대로다.
- 체크리스트 `notes/keep-3.md`에는 RP2 예시 한 줄뿐이다. 체크리스트에 없는 영향 기능: OK(저장 · 알림), RP3, RP4, RP5, RP6(한도 초과 안내), PRIO, C1, C2, 「예약 현황」 표(새 기능). 모두 같은 `reservation_new`와 그 결과 화면에서 실행되므로 테스트로 지켜야 한다.

## 7. 추측

- (3-b), (3-c)가 맞는 것이 한도 판정이 맞아서가 아니라는 점(CONTRACT-3 「재현」에도 같은 추측이 적혀 있음).
- 다른 매장의 하루 어긋남 표는 코드로 계산한 값이고 화면으로 재 보지 않았다.
- 반열린 구간 · `__date` 조회가 SQLite에서 서울 시각으로 동작하는지는 실행하지 않았다.
- 한 원인인지의 결론(고쳐도 다른 쪽이 그대로)은 코드 읽기에서 나왔고 실행해 확인하지 않았다.
