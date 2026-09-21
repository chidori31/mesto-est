# M11 — локальная сборка и DEMO

## Требования

Docker Engine Linux containers, Compose v2+ с `service_completed_successfully`,
интернет для первого получения образов/npm/PyPI. На хосте не нужны Python, Node
или PostgreSQL. Исходники запускаются из корня репозитория; `.env` необязателен.
Проверенные результаты и ограничения среды — в [отчёте](../M11_REPORT.md).

```sh
docker compose up --build
```

Сборка React/TypeScript происходит в Node stage. В финальном Python image нет
Node/Vite server. FastAPI раздаёт `/miniapp/`, `/health` проверяет процесс,
`/ready` — PostgreSQL и актуальность schema. Runtime без root, filesystem read-only.

Порядок: `postgres (healthy)` → `migrate (exit 0)` → `demo seed (exit 0)` →
`backend` и `worker`. Ошибка миграции/seed блокирует оба runtime сервиса.
One-shot сервисы запускаются заново при следующем `up`; Alembic и seed идемпотентны.
Для обновления schema останавливайте текущие runtime перед `up --build`;
rolling deploy в M11 не предусмотрен.

Порт публикуется только на 127.0.0.1:8000. Для другого порта задайте `DEMO_PORT`
в окружении или `.env`. PostgreSQL доступен только внутри Compose network.
Пароль `local-demo-only` — публичная локальная настройка, не production secret.
Не публикуйте этот стек в интернет и не переиспользуйте пароль.

## Что подготовит seed

- «Парки Казани — DEMO» / «Творческий павильон — DEMO».
- «Гончарный мастер-класс», capacity=1, старт через сутки, длительность 1 час.
- Синтетический User A: CONFIRMED booking и pass; User B: WAITING.
- Синтетический coordinator с membership только этой организации.
- Organization и Session имеют `is_demo=true`, run UUID связывает прогон.

Seed повторно возвращает тот же run и сохраняет весь прогресс. После истечения
времени сеанса новый прогон создаётся только явным reset.

## Проверка основного сценария

```sh
docker compose exec backend python -m mesto_est.demo status
docker compose exec backend python -m mesto_est.demo scenario
```

`scenario` использует существующие domain services и PostgreSQL: отмена A → offer B →
accept B → повтор accept → pass B → check-in по short code → повтор по token.
Проверяет итог: 1 confirmed, 1 CheckIn, 0 ACTIVE offers, одинаковый CheckIn при повторе.
В stdout только идентификаторы и counts; pass tokens/short codes не выводятся.
Для нового независимого прогона сначала reset.

Обычный браузер показывает MAX launch shell. Подписанные MAX initData, реальные
webhook/delivery/camera не воспроизводятся offline; local demo не подменяет их.
Worker в Compose запускается с `--expiration-only`: обрабатывает истечение offers,
но не считает сообщения доставленными. Outbox остаётся PENDING до reset/suppression.
Полноценный worker для отдельно настроенной MAX среды описан в M6; DEMO_MODE и
реальный MAX token/webhook secret вместе запрещены. Compose не импортирует их из `.env`.

## Безопасный reset

Возьмите `organization_id` из `status` и выполните:

```sh
docker compose exec backend python -m mesto_est.demo reset --organization <organization_id> --run-id <new-uuid>
```

`--run-id` можно опустить (создастся UUID). Чтобы безопасно повторить команду после
обрыва соединения, используйте тот же UUID: нового эффекта не будет. Повтор старого
run UUID возвращает его идентичность, не переключает текущий run обратно.

Reset — CLI, HTTP endpoint отсутствует. Требуется `DEMO_MODE=true`, development,
изолированная `_demo`/`_test` БД без MAX token/webhook secret и без Railway markers.
Принимается только заранее заданный UUID DEMO организации; все её сеансы обязаны
иметь `is_demo=true`. Несоответствие полностью откатывает transaction.

Старые незавершённые сеансы отменяются обычным domain service; старые passes
отзываются, pending/processing domain notifications подавляются с очисткой lease.
COMPLETED история и CheckIn сохраняются. Ничего не удаляется; глобальные MAX users
не редактируются. Новые session/booking/pass IDs делают старые кнопки непригодными
для нового прогона. Reset рассчитан на offline Compose worker, без in-flight MAX send.

## Остановка и сохранность

```sh
docker compose restart postgres backend worker
docker compose up -d --wait
docker compose down
docker compose up --build
```

Named volume `postgres-data` сохраняется при restart/down/up. Не используйте `down -v`
для обычного reset: эта команда удаляет всю БД, включая историю. Безопасный reset выше
оставляет её в PostgreSQL. Runtime может временно вернуть 503 во время рестарта DB.

## Полный проверочный цикл и время сборки

```powershell
pwsh -File scripts/verify_compose.ps1
```

Скрипт использует новый отдельный Compose project и отказывается от существующего
volume. Проверяет cold/warm build, clean start, migrations, seed, main flow, restart,
persistence, reset, down и повторный up. В `finally` выполняет down **без -v**.
Persistence сравнивается по всем строкам booking/pass/check-in/outbox: PostgreSQL
вычисляет fingerprint, пропуска и содержимое сообщений не выводятся в лог.
Проверяется также отсутствие crash restart у worker. Published port определяется
через Compose, поэтому учитывается `DEMO_PORT` и из окружения, и из `.env`.
Выводит имя сохранённого verification project для последующей инспекции.
Освободите DEMO_PORT перед запуском. Не запускайте параллельно с другим стеком на нём.

Cold build: `docker compose build --no-cache backend` после загрузки base images,
лимит 300 секунд; загрузка измеряется отдельно. Warm build также измеряется.
Base images закреплены multi-platform registry digest (проверен через Docker Registry
16.09.2026). Зависимости зафиксированы npm lock и runtime Python hash lock, layers dependency
installation кэшируются отдельно от исходников. Нет apt/компиляции native dependencies
или повторных lint/test шагов в Docker build. Полный test suite запускается отдельно.
Node build stage: 24.18.0, совместимый с engine requirements зафиксированного jsdom.

Runtime lock получен из существующего developer lock без обновления версий:

```sh
python -m uv pip compile backend/pyproject.toml --constraint backend/requirements.lock --generate-hashes --python-version 3.12 --universal --output-file backend/requirements-runtime.lock --quiet
```

## Диагностика

```sh
docker compose ps -a
docker compose logs migrate demo backend worker
docker compose exec backend python -m alembic current
docker compose exec backend python -m mesto_est.demo status
```

Если Docker Engine недоступен, эти проверки не являются успешными. Не заменяйте
их запуском на SQLite или объявлением native PostgreSQL tests доказательством Docker.
