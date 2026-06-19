import logging
from flask import Flask, render_template_string
from sqlalchemy import func, select

from agent.db import PostLog, TelegramGroup, get_session

logger = logging.getLogger(__name__)

TEMPLATE = """
<!doctype html>
<title>JobMagica Telegram Agent Dashboard</title>
<h1>JobMagica Telegram Agent Dashboard</h1>
<p><strong>Groups discovered:</strong> {{ groups_count }}</p>
<p><strong>Posts logged:</strong> {{ posts_count }}</p>
<p><strong>Success rate:</strong> {{ success_rate }}</p>
<h2>Recent groups</h2>
<ul>
{% for group in groups %}
  <li>{{ group.title }} ({{ group.member_count }} members) - {{ group.posting_permission and 'Can post' or 'No post' }}</li>
{% endfor %}
</ul>
<h2>Recent posts</h2>
<ul>
{% for post in posts %}
  <li>{{ post.timestamp }} | {{ post.group_name }} | {{ post.content_title }} | {{ post.status }}</li>
{% endfor %}
</ul>
"""


class DashboardServer:
    def __init__(self, SessionLocal):
        self.SessionLocal = SessionLocal
        self.app = Flask(__name__)
        self._configure_routes()

    def _configure_routes(self):
        @self.app.route("/")
        def index():
            session = get_session(self.SessionLocal)
            try:
                groups = session.execute(select(TelegramGroup).order_by(TelegramGroup.join_date.desc()).limit(10)).scalars().all()
                posts = session.execute(select(PostLog).order_by(PostLog.timestamp.desc()).limit(10)).scalars().all()
                success_count = session.execute(select(func.count()).select_from(PostLog).where(PostLog.status == "success")).scalar_one() or 0
                failure_count = session.execute(select(func.count()).select_from(PostLog).where(PostLog.status == "failed")).scalar_one() or 0
                total = success_count + failure_count
                success_rate = f"{(success_count / total * 100):.1f}%" if total else "0%"
                post_rows = [
                    {
                        "timestamp": p.timestamp,
                        "group_name": p.group.title if p.group else "unknown",
                        "content_title": p.content_title,
                        "status": p.status,
                    }
                    for p in posts
                ]
                return render_template_string(
                    TEMPLATE,
                    groups_count=len(groups),
                    posts_count=len(posts),
                    success_rate=success_rate,
                    groups=groups,
                    posts=post_rows,
                )
            finally:
                session.close()

    def run(self, host="0.0.0.0", port=5000):
        logger.info("Starting dashboard on http://%s:%s", host, port)
        self.app.run(host=host, port=port)
