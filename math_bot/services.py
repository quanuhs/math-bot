import json
import hashlib
import hmac
import secrets

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from .models import Assignment, ClassGroup, Submission, Subject, Task, User


class ClassroomService:
    """Platform-independent classroom operations for one database session."""

    def __init__(self, session):
        self.session = session

    def user(self, platform_user_id, platform="vk"):
        return self.session.scalar(
            select(User).where(
                User.platform == platform,
                User.platform_user_id == int(platform_user_id),
            )
        )

    def ensure_user(self, platform_user_id, is_admin=False, platform="vk"):
        user = self.user(platform_user_id, platform)
        if user is None:
            user = User(
                platform=platform,
                platform_user_id=int(platform_user_id),
                is_admin=is_admin,
            )
            self.session.add(user)
        elif is_admin:
            user.is_admin = True
        return user

    def register(self, platform_user_id, group_code, password, platform="vk"):
        group = self.session.get(ClassGroup, group_code)
        if group is None or not self._check_password(password, group.password_hash):
            return False
        user = self.ensure_user(platform_user_id, platform=platform)
        user.group_code = group.code
        user.state = ""
        user.state_data = "{}"
        return True

    def create_group(self, code, password):
        code = code.strip()
        if not code or not password:
            raise ValueError("Group code and password cannot be empty.")
        if self.session.get(ClassGroup, code):
            raise ValueError("A group with that code already exists.")
        self.session.add(
            ClassGroup(code=code, password_hash=self._hash_password(password))
        )

    def create_subject(self, name):
        name = name.strip()
        if len(name) < 3:
            raise ValueError("Subject names must contain at least 3 characters.")
        exists = self.session.scalar(select(Subject.id).where(Subject.name.ilike(name)))
        if exists:
            raise ValueError("A subject with that name already exists.")
        subject = Subject(name=name)
        self.session.add(subject)
        self.session.flush()
        return subject

    def create_task(self, subject_id, name, material_ids):
        subject = self.session.get(Subject, int(subject_id))
        if subject is None:
            raise ValueError("Subject not found.")
        name = name.strip()
        if not name:
            raise ValueError("Task name cannot be empty.")
        task = Task(
            subject=subject,
            name=name,
            material_ids=json.dumps(list(material_ids)),
        )
        self.session.add(task)
        self.session.flush()
        return task

    def assign_task(self, group_code, task_id, due_at=None):
        group = self.session.get(ClassGroup, group_code)
        task = self.session.get(Task, int(task_id))
        if group is None:
            raise ValueError("Group not found.")
        if task is None:
            raise ValueError("Task not found.")
        if task.subject not in group.subjects:
            raise ValueError("Assign the task's subject to this group first.")
        duplicate = self.session.scalar(
            select(Assignment.id).where(
                Assignment.group_code == group_code,
                Assignment.task_id == task.id,
            )
        )
        if duplicate:
            raise ValueError("This task is already assigned to that group.")
        assignment = Assignment(group=group, task=task, due_at=due_at)
        self.session.add(assignment)
        self.session.flush()
        return assignment

    def remove_assignment(self, group_code, task_id):
        assignment = self.session.scalar(
            select(Assignment).where(
                Assignment.group_code == group_code,
                Assignment.task_id == int(task_id),
            )
        )
        if assignment is None:
            raise ValueError("Assignment not found.")
        self.session.delete(assignment)

    def add_subject_to_group(self, group_code, subject_id):
        group = self._group(group_code)
        subject = self._subject(subject_id)
        if subject not in group.subjects:
            group.subjects.append(subject)

    def remove_subject_from_group(self, group_code, subject_id):
        group = self._group(group_code)
        subject = self._subject(subject_id)
        if subject in group.subjects:
            group.subjects.remove(subject)

    def delete_group(self, group_code):
        group = self._group(group_code)
        code = group.code
        for user in list(group.users):
            user.group_code = None
            user.state = ""
            user.state_data = "{}"
        self.session.delete(group)
        return code

    def delete_subject(self, subject_id):
        subject = self._subject(subject_id)
        name = subject.name
        self.session.delete(subject)
        return name

    def subjects_for_user(self, user):
        if user.is_admin:
            return list(self.session.scalars(select(Subject).order_by(Subject.name)))
        if user.group is None:
            return []
        return sorted(user.group.subjects, key=lambda subject: subject.name.lower())

    def subjects_for_group(self, group_code):
        group = self._group(group_code)
        return sorted(group.subjects, key=lambda subject: subject.name.lower())

    def groups_for_subject(self, subject_id):
        subject = self._subject(subject_id)
        return sorted(subject.groups, key=lambda group: group.code.lower())

    def students_for_group(self, group_code):
        return list(
            self.session.scalars(
                select(User)
                .where(User.group_code == group_code, User.is_admin.is_(False))
                .order_by(User.platform_user_id)
            )
        )

    def tasks_for_subject(self, subject_id):
        self._subject(subject_id)
        return list(
            self.session.scalars(
                select(Task).where(Task.subject_id == int(subject_id)).order_by(Task.id)
            )
        )

    def tasks(self):
        return list(
            self.session.scalars(
                select(Task).options(joinedload(Task.subject)).order_by(Task.subject_id, Task.id)
            )
        )

    def assignments_for_user(self, user, subject_id=None):
        if user.group_code is None:
            return []
        statement = (
            select(Assignment)
            .join(Assignment.task)
            .options(joinedload(Assignment.task).joinedload(Task.subject))
            .where(Assignment.group_code == user.group_code)
            .order_by(Assignment.due_at.is_(None), Assignment.due_at, Assignment.id)
        )
        if subject_id is not None:
            statement = statement.where(Task.subject_id == int(subject_id))
        return list(self.session.scalars(statement).unique())

    def assignments_for_group(self, group_code, subject_id=None):
        self._group(group_code)
        statement = (
            select(Assignment)
            .join(Assignment.task)
            .options(joinedload(Assignment.task).joinedload(Task.subject))
            .where(Assignment.group_code == group_code)
            .order_by(Assignment.due_at.is_(None), Assignment.due_at, Assignment.id)
        )
        if subject_id is not None:
            statement = statement.where(Task.subject_id == int(subject_id))
        return list(self.session.scalars(statement).unique())

    def tasks_available_to_group(self, group_code, subject_id=None):
        group = self._group(group_code)
        assigned_ids = select(Assignment.task_id).where(Assignment.group_code == group_code)
        statement = select(Task).where(
            Task.subject_id.in_([subject.id for subject in group.subjects]),
            Task.id.not_in(assigned_ids),
        )
        if subject_id is not None:
            statement = statement.where(Task.subject_id == int(subject_id))
        return list(self.session.scalars(statement.order_by(Task.id)))

    def submission(self, user, assignment_id):
        return self.session.scalar(
            select(Submission).where(
                Submission.user_id == user.id,
                Submission.assignment_id == int(assignment_id),
            )
        )

    def has_submissions_to_review(self, group_code=None, task_id=None, assignment_id=None):
        statement = (
            select(Submission.id)
            .join(Assignment, Submission.assignment_id == Assignment.id)
            .where(Submission.status == 1)
        )
        if group_code is not None:
            statement = statement.where(Assignment.group_code == group_code)
        if task_id is not None:
            statement = statement.where(Assignment.task_id == int(task_id))
        if assignment_id is not None:
            statement = statement.where(Assignment.id == int(assignment_id))
        return self.session.scalar(statement.limit(1)) is not None

    def submit_files(self, user, assignment_id, file_ids):
        assignment = self._assignment(assignment_id)
        if user.group_code != assignment.group_code:
            raise ValueError("This assignment does not belong to your group.")
        submission = self.submission(user, assignment.id)
        if submission is None:
            submission = Submission(user=user, assignment=assignment)
            self.session.add(submission)
        existing_ids = json.loads(submission.file_ids or "[]")
        submission.file_ids = json.dumps(existing_ids + list(file_ids))
        submission.status = 1
        return submission

    def review_submission(self, platform_user_id, assignment_id, status, platform="vk"):
        if status not in (0, 2, 3):
            raise ValueError("Unsupported review status.")
        assignment = self._assignment(assignment_id)
        user = self.user(platform_user_id, platform)
        if user is None or user.group_code != assignment.group_code:
            raise ValueError("Student or assignment not found.")
        submission = self.submission(user, assignment_id)
        if submission is None:
            raise ValueError("No submission exists for this assignment.")
        submission.status = status
        return submission

    def task(self, task_id):
        task = self.session.get(Task, int(task_id))
        if task is None:
            raise ValueError("Task not found.")
        return task

    def subject(self, subject_id):
        return self._subject(subject_id)

    def assignment(self, assignment_id):
        return self._assignment(assignment_id)

    def group(self, group_code):
        return self.session.get(ClassGroup, group_code)

    def groups(self):
        return list(self.session.scalars(select(ClassGroup).order_by(ClassGroup.code)))

    def subjects(self):
        return list(self.session.scalars(select(Subject).order_by(Subject.name)))

    def set_state(self, user, state="", data=None):
        user.state = state
        user.state_data = json.dumps(data or {})

    @staticmethod
    def state_data(user):
        try:
            return json.loads(user.state_data or "{}")
        except (TypeError, ValueError):
            return {}

    def _assignment(self, assignment_id):
        assignment = self.session.scalar(
            select(Assignment)
            .options(joinedload(Assignment.task).joinedload(Task.subject))
            .where(Assignment.id == int(assignment_id))
        )
        if assignment is None:
            raise ValueError("Assignment not found.")
        return assignment

    def _group(self, group_code):
        group = self.session.get(ClassGroup, group_code)
        if group is None:
            raise ValueError("Group not found.")
        return group

    def _subject(self, subject_id):
        subject = self.session.get(Subject, int(subject_id))
        if subject is None:
            raise ValueError("Subject not found.")
        return subject

    @staticmethod
    def _hash_password(password):
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200000)
        return "{}${}${}".format(
            200000,
            salt.hex(),
            digest.hex(),
        )

    @staticmethod
    def _check_password(password, stored_hash):
        try:
            iterations, salt_hex, digest_hex = stored_hash.split("$", 2)
            actual = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
            )
            return hmac.compare_digest(actual.hex(), digest_hex)
        except (AttributeError, TypeError, ValueError):
            return False
