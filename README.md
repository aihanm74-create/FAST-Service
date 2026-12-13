# FAST Service — Жабдыққа техникалық қызмет көрсету және клиенттік тапсырыстар платформасы (№37 нұсқа)

Django негізінде жасалған, **интерактивті 3D модельдері (Three.js)** бар жабдықтар тізілімі, қызмет көрсету кестесі, жөндеу тарихы және клиенттік тапсырыстар жүйесі.

## 1. Деректер қорының құрылымы (ER-сызба)

```
+------------------+       1:N       +-------------------+
|  AssetCategory   |---------------->|       Asset       |
|  title, code     |                 | title, asset_tag  |
|  model_3d_type   |                 | interval_days     |
+------------------+                 | last_service_at   |
                                     | next_service_at   |
                                     +----+---------+----+
                                          |         |
                         1:N              |         | 1:N
                         v                |         v
+------------------+   1:N   +------------+--+   +--+----------------+
|       User       |-------->| ClientOrder   |   |  ServiceSchedule  |
| (Manager /       |         | urgency, status|   | kind, planned_date|
|  Engineer /      |         +-------+-------+   | status            |
|  Client)         |                 | 1:1       +---------+---------+
+--------+---------+                 +---------------------->| 1:1
         |                                                   v
         | 1:N                                     +-------------------+
         +---------------------------------------->|      WorkLog      |
                                                   | performed_at      |
                                                   | summary, parts    |
                                                   | cost              |
                                                   +-------------------+
```

## 2. Іске қосу қадамдары

```bash
cd equipment_service
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

## 3. Пайдаланушы рөлдері және демо тіркелгілер

- **Басшы (`Manager`)**: `manager` / `Manager12345!`
  - Мерзімі өткен жұмыстарды бақылайды, клиент тапсырыстарын растайды, жаңа жабдық қосады, өңдейді және архивтейді.
- **Инженер (`Engineer`)**: `engineer` / `Engineer12345!`
  - Өзіне бекітілген және ашық жұмыстарды көреді, орындалған жұмысты тіркейді (келесі ТҚК күні автоматты есептеледі).
- **Клиент (`Client`)**: `client` / `Client12345!`
  - 3D жабдықтарды қарайды, жөндеуге немесе техникалық қызмет көрсетуге онлайн тапсырыс береді және мәртебесін бақылайды.

## Studio V3
Windows: `START_WINDOWS.bat` (demo only). Existing databases: back up db.sqlite3, then migrate; seed_demo is for demonstration accounts. Run `python manage.py test` to check the business rule, duplicate completion, permissions and schedule page.

### Деректер қорының сызбасы
```mermaid
erDiagram
    AssetCategory ||--o{ Asset : category
    Asset ||--o{ ServiceSchedule : schedules
    Asset ||--o{ WorkLog : history
    User ||--o{ ServiceSchedule : engineer
    User ||--o{ WorkLog : engineer
    ServiceSchedule o|--o| WorkLog : completion
    User ||--o{ ClientOrder : client
    Asset ||--o{ ClientOrder : requests
```

### Қорғау сценарийі
Басшы кестеден мерзімі өткен жұмысты табады. Инженер тапсырманы ашады, орындалған күнді және сипаттаманы енгізеді. Келесі күн автоматты есептеледі. Болашақ күнді енгізу немесе жабылған жұмысты қайта аяқтау қабылданбайды. Клиентке кестені басқару рұқсаты берілмейді. Инженер рөлін әкімші береді.

## V6
Profile: click your name in the sidebar. Upload PNG/JPEG up to 5 MB; change password separately. Analytics includes engineer workload and monthly totals; XLSX and PDF downloads are manager-only. PDF requires Arial (Windows) or DejaVu Sans (Linux).

### Deployment checklist
Create a private GitHub repository, push source (not .env, database, media or virtualenv). On a Python hosting service with persistent storage, install requirements, set SECRET_KEY to a unique random value, DEBUG=False, ALLOWED_HOSTS to the actual domain, configure HTTPS and static file serving from staticfiles, then run `python manage.py migrate` and `python manage.py collectstatic --noinput`. Use equipment_service.wsgi:application as the WSGI entry point. Do not seed demo credentials on public hosting. Create a real administrator with createsuperuser. Back up SQLite and media. Run `python manage.py check --deploy` and `python manage.py test` before publishing. No hosting account or repository has been created by this archive.

### ER diagram (V6 addition)
User 1 — 0..1 UserProfile; existing Asset, AssetCategory, ServiceSchedule, WorkLog, ClientOrder and AuditEvent relationships remain unchanged.
