from agent.config import Settings
from agent.db import init_db
from agent.dashboard import DashboardServer


def main():
    settings = Settings()
    engine, SessionLocal = init_db(settings.DATABASE_URL)
    dashboard = DashboardServer(SessionLocal)
    dashboard.run()


if __name__ == "__main__":
    main()
