from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
    Index,
)
from sqlalchemy.orm import declarative_base, relationship


Base = declarative_base()

group_subjects = Table(
    "class_group_subjects",
    Base.metadata,
    Column("group_code", String(80), ForeignKey("class_groups.code"), primary_key=True),
    Column("subject_id", Integer, ForeignKey("subjects.id"), primary_key=True),
)


class User(Base):
    __tablename__ = "users"

    __table_args__ = (
        UniqueConstraint("platform", "platform_user_id", name="uq_user_platform_identity"),
        Index("ix_users_group_code", "group_code"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    platform = Column(String(24), nullable=False, default="vk")
    platform_user_id = Column(BigInteger, nullable=False)
    group_code = Column(String(80), ForeignKey("class_groups.code"), nullable=True)
    is_admin = Column(Boolean, nullable=False, default=False)
    state = Column(String(40), nullable=False, default="")
    state_data = Column(Text, nullable=False, default="{}")

    group = relationship("ClassGroup", back_populates="users")
    submissions = relationship("Submission", back_populates="user", cascade="all, delete-orphan")


class ClassGroup(Base):
    __tablename__ = "class_groups"

    code = Column(String(80), primary_key=True)
    password_hash = Column(String(255), nullable=False)

    users = relationship("User", back_populates="group")
    subjects = relationship("Subject", secondary=group_subjects, back_populates="groups")
    assignments = relationship("Assignment", back_populates="group", cascade="all, delete-orphan")


class Subject(Base):
    __tablename__ = "subjects"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, unique=True)

    groups = relationship("ClassGroup", secondary=group_subjects, back_populates="subjects")
    tasks = relationship("Task", back_populates="subject", cascade="all, delete-orphan")


class Task(Base):
    __tablename__ = "class_tasks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    name = Column(String(255), nullable=False)
    material_ids = Column(Text, nullable=False, default="[]")

    subject = relationship("Subject", back_populates="tasks")
    assignments = relationship("Assignment", back_populates="task", cascade="all, delete-orphan")


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = (UniqueConstraint("group_code", "task_id", name="uq_assignment_group_task"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    group_code = Column(String(80), ForeignKey("class_groups.code"), nullable=False)
    task_id = Column(Integer, ForeignKey("class_tasks.id"), nullable=False)
    due_at = Column(DateTime, nullable=False)

    group = relationship("ClassGroup", back_populates="assignments")
    task = relationship("Task", back_populates="assignments")
    submissions = relationship("Submission", back_populates="assignment", cascade="all, delete-orphan")


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (UniqueConstraint("user_id", "assignment_id", name="uq_submission_user_assignment"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    assignment_id = Column(Integer, ForeignKey("assignments.id"), nullable=False)
    status = Column(Integer, nullable=False, default=0)
    file_ids = Column(Text, nullable=False, default="[]")

    user = relationship("User", back_populates="submissions")
    assignment = relationship("Assignment", back_populates="submissions")
