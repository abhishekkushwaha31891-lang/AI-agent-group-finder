import datetime
from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text, create_engine, ForeignKey
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

Base = declarative_base()


class TelegramAccount(Base):
    __tablename__ = "telegram_accounts"

    id = Column(Integer, primary_key=True)
    phone = Column(String, unique=True, nullable=False)
    last_active = Column(DateTime, default=datetime.datetime.utcnow)
    is_backup = Column(Boolean, default=False)
    banned = Column(Boolean, default=False)
    notes = Column(Text)


class TelegramGroup(Base):
    __tablename__ = "telegram_groups"

    id = Column(Integer, primary_key=True)
    group_id = Column(String, unique=True, nullable=False)
    title = Column(String, nullable=False)
    username = Column(String)
    invite_link = Column(String)
    member_count = Column(Integer)
    join_date = Column(DateTime, default=datetime.datetime.utcnow)
    posting_permission = Column(Boolean, default=False)
    last_activity = Column(DateTime)
    language = Column(String)
    source_keyword = Column(String)
    processed = Column(Boolean, default=False)
    posted = relationship("PostLog", back_populates="group")


class ContentItem(Base):
    __tablename__ = "content_items"

    id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    url = Column(String, nullable=False)
    content_type = Column(String, nullable=False)
    media_path = Column(String)
    media_type = Column(String, default="text")
    summary = Column(Text)
    published_at = Column(DateTime, default=datetime.datetime.utcnow)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    processed = Column(Boolean, default=False)
    generated_message = Column(Text)
    posts = relationship("PostLog", back_populates="content")


class PostLog(Base):
    __tablename__ = "post_logs"

    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    telegram_account = Column(String, nullable=False)
    group_id = Column(Integer, ForeignKey("telegram_groups.id"))
    content_id = Column(Integer, ForeignKey("content_items.id"))
    content_title = Column(String)
    content_type = Column(String)
    status = Column(String)
    message_id = Column(String)
    error_message = Column(Text)
    group = relationship("TelegramGroup", back_populates="posted")
    content = relationship("ContentItem", back_populates="posts")


def init_db(database_url: str):
    engine = create_engine(database_url, future=True)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    return engine, SessionLocal


def create_tables(engine):
    Base.metadata.create_all(engine)


def get_session(SessionLocal):
    return SessionLocal()


def safe_commit(session):
    try:
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        raise
