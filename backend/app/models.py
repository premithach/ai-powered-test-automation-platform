"""SQLAlchemy representation of the application's persisted entities."""
from sqlalchemy import BigInteger, ForeignKey, Integer, LargeBinary, String, Text, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    recovery_hash: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("''"))
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    email: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[str] = mapped_column(String, nullable=False)
    projects: Mapped[list["Project"]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    sessions: Mapped[list["Session"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Project(Base):
    plan: Mapped[str] = mapped_column(Text, server_default=text("'{}'"))
    __tablename__ = "projects"
    archived_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("''"))
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default=text("''"))
    color: Mapped[str] = mapped_column(String, nullable=False, default="#5148e5", server_default=text("'#5148e5'"))
    created_at: Mapped[str] = mapped_column(String, nullable=False)
    owner_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    owner: Mapped[User | None] = relationship(back_populates="projects")
    requirements: Mapped[list["Requirement"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    repositories: Mapped[list["Repository"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    executions: Mapped[list["Execution"]] = relationship(back_populates="project", cascade="all, delete-orphan")


class Session(Base):
    __tablename__ = "sessions"
    token_hash: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[str] = mapped_column(String, nullable=False)
    user: Mapped[User] = relationship(back_populates="sessions")


class Repository(Base):
    __tablename__ = "repositories"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String, nullable=False)
    default_branch: Mapped[str] = mapped_column(String, nullable=False)
    indexed_at: Mapped[str] = mapped_column(String, nullable=False)
    project: Mapped[Project] = relationship(back_populates="repositories")
    files: Mapped[list["RepositoryFile"]] = relationship(back_populates="repository", cascade="all, delete-orphan")


class RepositoryFile(Base):
    __tablename__ = "repository_files"
    embedding: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("''"))
    id: Mapped[str] = mapped_column(String, primary_key=True)
    repository_id: Mapped[str] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), nullable=False, index=True)
    path: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    repository: Mapped[Repository] = relationship(back_populates="files")


class Requirement(Base):
    __tablename__ = "requirements"
    business_rules: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("''"))
    preconditions: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("''"))
    expected_outcomes: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("''"))
    revisions: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'[]'"))
    attachment: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    acceptance_criteria: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default=text("''"))
    status: Mapped[str] = mapped_column(String, nullable=False, default="Draft", server_default=text("'Draft'"))
    created_at: Mapped[str] = mapped_column(String, nullable=False)
    source_filename: Mapped[str] = mapped_column(String, nullable=False, default="", server_default=text("''"))
    project: Mapped[Project] = relationship(back_populates="requirements")
    test_cases: Mapped[list["TestCase"]] = relationship(back_populates="requirement", cascade="all, delete-orphan")


class TestCase(Base):
    __tablename__ = "test_cases"
    severity: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'Medium'"))
    test_data: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("''"))
    id: Mapped[str] = mapped_column(String, primary_key=True)
    requirement_id: Mapped[str] = mapped_column(ForeignKey("requirements.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default=text("''"))
    category: Mapped[str] = mapped_column(String, nullable=False, default="Positive", server_default=text("'Positive'"))
    priority: Mapped[str] = mapped_column(String, nullable=False, default="Medium", server_default=text("'Medium'"))
    preconditions: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default=text("''"))
    steps: Mapped[str] = mapped_column(Text, nullable=False, default="[]", server_default=text("'[]'"))
    expected_result: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default=text("''"))
    status: Mapped[str] = mapped_column(String, nullable=False, default="Draft", server_default=text("'Draft'"))
    created_at: Mapped[str] = mapped_column(String, nullable=False)
    requirement: Mapped[Requirement] = relationship(back_populates="test_cases")
    scripts: Mapped[list["Script"]] = relationship(back_populates="test_case", cascade="all, delete-orphan")


class Script(Base):
    __tablename__ = "scripts"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    test_case_id: Mapped[str] = mapped_column(ForeignKey("test_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, default="Draft", server_default=text("'Draft'"))
    created_at: Mapped[str] = mapped_column(String, nullable=False)
    test_case: Mapped[TestCase] = relationship(back_populates="scripts")


class Execution(Base):
    options: Mapped[str] = mapped_column(Text, server_default=text("'{}'"))
    delivery: Mapped[str] = mapped_column(Text, server_default=text("''"))
    flaky: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    video: Mapped[bytes | None] = mapped_column(LargeBinary)
    trace: Mapped[bytes | None] = mapped_column(LargeBinary)
    __tablename__ = "executions"
    browser: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'chromium'"))
    investigation: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("''"))
    script_snapshot: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("''"))
    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String, nullable=False)
    passed: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    total: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default=text("''"))
    created_at: Mapped[str] = mapped_column(String, nullable=False)
    script_id: Mapped[str | None] = mapped_column(ForeignKey("scripts.id", name="fk_executions_script_id_scripts", ondelete="SET NULL"), nullable=True, index=True)
    logs: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default=text("''"))
    error: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default=text("''"))
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    code_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    screenshot: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    project: Mapped[Project] = relationship(back_populates="executions")


class AISettings(Base):
    __tablename__ = "ai_settings"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    provider: Mapped[str] = mapped_column(String, nullable=False)
    profiles: Mapped[str] = mapped_column(Text, nullable=False)


class ProjectViewer(Base):
    role: Mapped[str] = mapped_column(Text, server_default=text("'Viewer'"))
    __tablename__ = "project_viewers"
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)


class ProviderUsage(Base):
    __tablename__ = "provider_usage"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    provider: Mapped[str] = mapped_column(String, primary_key=True)
    calls: Mapped[int] = mapped_column(BigInteger, nullable=False)
    reported: Mapped[int] = mapped_column(BigInteger, nullable=False)
    tokens: Mapped[int] = mapped_column(BigInteger, nullable=False)
    elapsed_ms: Mapped[int] = mapped_column(BigInteger, nullable=False)


class ReviewEvent(Base):
    __tablename__ = "review_events"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[str] = mapped_column(String)
    payload: Mapped[str] = mapped_column(Text)
