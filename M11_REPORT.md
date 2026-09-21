# MILESTONE REPORT — M11

> Public edition M17: machine home paths and live object/request IDs were redacted where present; original verification outcomes and timestamps are preserved. `PRIVATE-LIVE-REF-*` values are publication labels, not API inputs.

**DONE.** Проверка завершена 16.09.2026. M12 не начат.

## DONE

- Docker Compose запускает PostgreSQL, backend и worker. Собранная mini-app раздаётся FastAPI.
- PostgreSQL healthcheck → migrations → idempotent seed → API/worker исключают startup race.
- Persistent volume, `/health`, `/ready`, non-root/read-only runtime.
- Seed: «Парки Казани — DEMO», «Творческий павильон — DEMO», «Гончарный мастер-класс», capacity=1, A CONFIRMED, B WAITING.
- Demo-only reset сохраняет историю, отзывает passes, подавляет старый unsent outbox и создаёт новый run. Production запрещён.
- Все десять пунктов контейнерной проверки выполнены на реальном PostgreSQL.

## FILES

`backend/Dockerfile`, `backend/requirements-runtime.lock`, `compose.yaml`, `.dockerignore`, `.env.example`, `.gitignore`, `backend/src/mesto_est/demo.py`, `backend/src/mesto_est/settings.py`, `backend/tests/integration/test_demo.py`, `backend/tests/test_demo_settings.py`, `scripts/verify_compose.ps1`, `README.md`, `ARCHITECTURE.md`, `docs/M11_DESIGN.md`, `docs/M11_REPRODUCTION.md`.

Артефакты проверки:

- [Точные Compose команды и результаты](docs/M11_COMPOSE_VERIFICATION.txt).
- [Архив первой попытки: TDD, native tests, прежний Docker blocker](docs/M11_INITIAL_ATTEMPT.md).

В этом продолжении изменены Node pin, verification script и документация. Domain code не менялся.

## VERIFICATION

Workspace: `<USER_HOME>\Documents\Codex\2026-09-16\firecrawl-plugin-app-6a314a73f8ac819195b0d55e36b9c609-openai-curated-2`.
Repository: `outputs/mesto-est`.

### Финальный полный запуск — PASS / exit 0

Из workspace:

```powershell
& outputs/mesto-est/scripts/verify_compose.ps1 *> work/m11/compose-final.log
```

Новый чистый project: `mesto-m11-verify-20260916142605`. Проверено отсутствие существующего volume.
Docker Engine 29.2.1, Compose 5.1.0, Linux containers / Docker Desktop; engine имеет 20 CPUs и 8,180,105,216 bytes RAM.
Образы закреплены digest: Python 3.12.12, Node 24.18.0, PostgreSQL 17.9.

| Требование | Факт |
|---|---|
| 1. Clean build `--no-cache` | PASS, 44.73s |
| 2. Clean start | PASS; API/PostgreSQL healthy, worker running |
| 3. Migrations | PASS; exit 0, `0003_worker (head)` |
| 4. Seed | PASS; A confirmed=1, B waiting=1 |
| 5. Restart PostgreSQL/API/worker | PASS |
| 6. Persistence | PASS; counts и fingerprints всех booking/pass/check-in/outbox rows совпали |
| 7. reset_demo | PASS; новый session ID, confirmed=1, waiting=1, checked_in=0 |
| 8. Full main domain scenario | PASS; cancel A → offer B → accept/retry → pass → short-code check-in/retry |
| 9. Stop `down`, без `-v` | PASS |
| 10. Second start | PASS; seed и все persisted rows сохранены |
| Worker crash loop | PASS; running=true, RestartCount=0 после второго старта |
| `/health`, `/ready`, `/miniapp/` | PASS; HTTP 200 |

**Build timings:** base pulls 16.74s (часть образов уже локальна), cold build после pre-pull **44.73s**, warm **6.65s**. Лимит 300s соблюдён. Первый предварительный цикл: pulls 43.43s, cold 96.21s, warm 5.62s. Это измерения текущего хоста, не гарантия для любой сети/машины.

Ключевые реально выполненные команды из repository root:

```powershell
docker compose -p mesto-m11-verify-20260916142605 build --no-cache backend
docker compose -p mesto-m11-verify-20260916142605 build backend
docker compose -p mesto-m11-verify-20260916142605 up --build -d --wait --wait-timeout 120
docker compose -p mesto-m11-verify-20260916142605 exec -T backend python -m alembic current
docker compose -p mesto-m11-verify-20260916142605 exec -T backend python -m mesto_est.demo scenario
docker compose -p mesto-m11-verify-20260916142605 restart postgres backend worker
docker compose -p mesto-m11-verify-20260916142605 up -d --wait --wait-timeout 120
docker compose -p mesto-m11-verify-20260916142605 exec -T backend python -m mesto_est.demo reset --organization 3f3f7aea-e160-576a-9a7c-8b2bcd59ba9b --run-id ff0e61c2-071d-4342-826a-2604fafee6de
docker compose -p mesto-m11-verify-20260916142605 down
docker compose -p mesto-m11-verify-20260916142605 up --build -d --wait --wait-timeout 120
docker compose -p mesto-m11-verify-20260916142605 ps -a
docker compose -p mesto-m11-verify-20260916142605 down
```

### Дополнительные проверки образа — PASS

```powershell
docker run --rm --entrypoint python mesto-est-local:m11 -m pip check
docker run --rm --entrypoint python mesto-est-local:m11 -c "import os,pathlib; assert os.getuid()==10001; assert pathlib.Path('/app/frontend/dist/index.html').is_file(); assert not list(pathlib.Path('/app').rglob('.env')); print('PASS: non-root image, frontend artifact, no .env')"
```

UID=10001, frontend artifact присутствует, `.env` отсутствует, зависимости согласованы. PowerShell AST parse обновлённого script — PASS. Финальный Docker build включает `npm ci` и `npm run build` (TypeScript + Vite) — PASS.

Предыдущие native проверки: 353 backend tests PASS; focused M11 15 PASS; frontend 23 PASS, TypeScript/ESLint/build/Ruff PASS. Они не запускались повторно в этом продолжении; точные команды, включая первоначальные FAIL и исправления, сохранены в архиве.

### Найдено и исправлено

- Первый build дал `EBADENGINE`: Node 24.14 ниже минимального 24.15 для pinned jsdom. Pin обновлён до 24.18.0; registry digest подтверждён HEAD. Финальная сборка без этого предупреждения.
- Script теперь восстанавливает caller cwd. Первый запуск оставлял cwd изменённым, поэтому последующий относительный read log не находил файл.
- Published port берётся из Compose, включая `.env` override.
- Persistence проверяется по всем строкам, а не только counts. Pass credentials и payload не выводятся.
- Все изменения проверены повторным полным циклом на новом project/volume.

## RISKS

- Default demo offline: worker выполняет expiration, но не отправляет реальные MAX сообщения и не ставит фиктивный SENT. **REAL MAX SMOKE TEST: NOT RUN.**
- Mini-app вне MAX показывает launch shell; CLI воспроизводит domain flow без authentication bypass.
- Pull/package downloads требуют сети. Rolling schema update не предусмотрен: остановите runtime перед обновлением.
- Verification volumes обоих прогонов сохранены; контейнеры остановлены.

## DECISIONS

Один image, static frontend, без Redis/Celery. Base images по digest, npm lock и Python hash lock. Без apt/native compilation. Loopback-only backend port, PostgreSQL без host port. Seed не сбрасывает прогресс; reset без DELETE/TRUNCATE/down -v. Production guards и DEV auth protections сохранены.

Startup barriers следуют [официальной документации Compose](https://docs.docker.com/compose/how-tos/startup-order/).

## BLOCKERS

Нет блокеров M11. Docker Engine теперь доступен. В этом продолжении служебные sockets не удалялись, factory reset не выполнялся.

## NEXT

Остановиться. Ждать только **«Продолжай M12»**.

## REASONING

Завершение подтверждено реальным clean build/start, migration/seed, domain scenario, restart/reset/down/up и сравнением persisted rows. Native tests не подменяют контейнерную проверку: она теперь выполнена отдельно и полностью.
