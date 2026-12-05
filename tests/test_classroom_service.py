import json
import os
import tempfile
import unittest
from datetime import datetime

from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

from math_bot.database import build_database, initialize_database
from math_bot.models import Base
from math_bot.services import ClassroomService


class ClassroomServiceTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:", future=True)
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(bind=self.engine, expire_on_commit=False, future=True)()
        self.service = ClassroomService(self.session)

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def test_group_registration_assignment_submission_and_review(self):
        self.service.create_group("class-a", "secret")
        self.assertFalse(self.service.register(100, "class-a", "incorrect"))
        self.assertTrue(self.service.register(100, "class-a", "secret"))

        subject = self.service.create_subject("Algebra")
        self.service.add_subject_to_group("class-a", subject.id)
        task = self.service.create_task(subject.id, "Exercises", ["material-1"])
        assignment = self.service.assign_task("class-a", task.id, datetime(2026, 12, 31, 23, 59))
        student = self.service.user(100)

        self.assertEqual([assignment.id], [item.id for item in self.service.assignments_for_user(student)])
        submission = self.service.submit_files(student, assignment.id, ["answer-1", "answer-2"])
        self.assertEqual(1, submission.status)
        self.assertEqual(["answer-1", "answer-2"], json.loads(submission.file_ids))

        reviewed = self.service.review_submission(100, assignment.id, 2)
        self.assertEqual(2, reviewed.status)

    def test_supplementing_a_reviewed_submission_marks_it_unread(self):
        self.service.create_group("class-a", "secret")
        self.service.register(100, "class-a", "secret")
        subject = self.service.create_subject("Algebra")
        self.service.add_subject_to_group("class-a", subject.id)
        task = self.service.create_task(subject.id, "Exercises", [])
        assignment = self.service.assign_task("class-a", task.id)
        student = self.service.user(100)

        self.service.submit_files(student, assignment.id, ["answer-1"])
        self.service.review_submission(100, assignment.id, 2)
        updated = self.service.submit_files(student, assignment.id, ["answer-2"])

        self.assertEqual(1, updated.status)
        self.assertEqual(["answer-1", "answer-2"], json.loads(updated.file_ids))
        self.assertTrue(self.service.has_submissions_to_review(assignment_id=assignment.id))

    def test_cannot_assign_task_before_group_has_subject(self):
        self.service.create_group("class-a", "secret")
        subject = self.service.create_subject("Algebra")
        task = self.service.create_task(subject.id, "Exercises", [])

        with self.assertRaisesRegex(ValueError, "subject to this group"):
            self.service.assign_task("class-a", task.id, datetime(2026, 12, 31))

    def test_task_and_submission_data_are_isolated_by_group(self):
        self.service.create_group("class-a", "secret")
        self.service.create_group("class-b", "secret")
        self.service.register(100, "class-a", "secret")
        subject = self.service.create_subject("Algebra")
        self.service.add_subject_to_group("class-a", subject.id)
        task = self.service.create_task(subject.id, "Exercises", [])
        assignment = self.service.assign_task("class-a", task.id, datetime(2026, 12, 31))

        with self.assertRaisesRegex(ValueError, "does not belong"):
            self.service.submit_files(self.service.ensure_user(200), assignment.id, ["answer"])

    def test_platform_user_ids_are_namespaced(self):
        vk_user = self.service.ensure_user(100, platform="vk")
        telegram_user = self.service.ensure_user(100, platform="telegram")

        self.assertNotEqual(vk_user.id, telegram_user.id)
        self.assertEqual(vk_user.id, self.service.user(100, "vk").id)
        self.assertEqual(telegram_user.id, self.service.user(100, "telegram").id)

    def test_configured_database_initializes_and_persists_records(self):
        with tempfile.TemporaryDirectory() as directory:
            database_url = "sqlite:///" + os.path.join(directory, "classroom.sqlite3")
            engine, session_factory = build_database(database_url)
            try:
                initialize_database(engine)
                with session_factory.begin() as session:
                    ClassroomService(session).create_group("class-a", "secret")

                with session_factory() as session:
                    group = ClassroomService(session).group("class-a")
                    self.assertIsNotNone(group)
                    self.assertTrue(
                        ClassroomService._check_password("secret", group.password_hash)
                    )
            finally:
                engine.dispose()

    def test_database_initialization_makes_legacy_assignment_deadline_nullable(self):
        with tempfile.TemporaryDirectory() as directory:
            database_url = "sqlite:///" + os.path.join(directory, "classroom.sqlite3")
            engine, session_factory = build_database(database_url)
            try:
                initialize_database(engine)
                with session_factory.begin() as session:
                    service = ClassroomService(session)
                    service.create_group("class-a", "secret")
                    subject = service.create_subject("Algebra")
                    service.add_subject_to_group("class-a", subject.id)
                    service.register(42, "class-a", "secret")
                    task = service.create_task(subject.id, "Old task", [])
                    assignment = service.assign_task(
                        "class-a", task.id, datetime(2026, 12, 31)
                    )
                    service.submit_files(service.user(42), assignment.id, ["answer-1"])

                with engine.connect() as connection:
                    connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
                    connection.commit()
                    try:
                        with connection.begin():
                            connection.exec_driver_sql(
                                """
                                CREATE TABLE assignments_old (
                                    id INTEGER NOT NULL PRIMARY KEY,
                                    group_code VARCHAR(80) NOT NULL
                                        REFERENCES class_groups (code),
                                    task_id INTEGER NOT NULL REFERENCES class_tasks (id),
                                    due_at DATETIME NOT NULL,
                                    CONSTRAINT uq_assignment_group_task
                                        UNIQUE (group_code, task_id)
                                )
                                """
                            )
                            connection.exec_driver_sql(
                                """
                                INSERT INTO assignments_old
                                SELECT id, group_code, task_id, due_at FROM assignments
                                """
                            )
                            connection.exec_driver_sql("DROP TABLE assignments")
                            connection.exec_driver_sql(
                                "ALTER TABLE assignments_old RENAME TO assignments"
                            )
                    finally:
                        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
                        connection.commit()

                initialize_database(engine)
                due_at = next(
                    column["nullable"]
                    for column in inspect(engine).get_columns("assignments")
                    if column["name"] == "due_at"
                )
                self.assertTrue(due_at)
                with session_factory.begin() as session:
                    service = ClassroomService(session)
                    task = service.create_task(1, "New task", [])
                    assignment = service.assign_task("class-a", task.id)
                    self.assertIsNone(assignment.due_at)
                    student = service.user(42)
                    old_assignment = service.assignments_for_group("class-a")[0]
                    self.assertEqual(
                        ["answer-1"],
                        json.loads(service.submission(student, old_assignment.id).file_ids),
                    )
                    self.assertEqual(
                        datetime(2026, 12, 31),
                        service.assignments_for_group("class-a")[0].due_at,
                    )
            finally:
                engine.dispose()


if __name__ == "__main__":
    unittest.main()
