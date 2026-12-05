import json
import unittest
from datetime import datetime

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from math_bot.handlers import BotHandler
from math_bot.models import Base, ClassGroup, Subject, Task, User
from math_bot.services import ClassroomService


class FakeTransport:
    def __init__(self):
        self.messages = []

    def send(self, user_id, text, buttons=None, forward_ids=None, inline=True):
        self.messages.append(
            {
                "user_id": user_id,
                "text": text,
                "buttons": buttons,
                "forward_ids": forward_ids,
                "inline": inline,
            }
        )


class BotHandlerTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:", future=True)
        Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(bind=self.engine, expire_on_commit=False, future=True)
        self.transport = FakeTransport()
        self.handler = BotHandler(self.session_factory, self.transport, [1])

    def tearDown(self):
        self.engine.dispose()

    def send(self, user_id, text="", message_id=None):
        self.handler.handle({"user_id": user_id, "text": text, "message_id": message_id})

    def test_admin_creation_flow_persists_task_materials(self):
        self.send(1)
        self.send(1, "!create_group")
        self.send(1, "class-a")
        self.send(1, "group-password")
        self.send(1, "!create_subject")
        self.send(1, "Algebra")
        self.send(1, "!create_task")
        self.send(1, message_id=501)
        self.send(1, "!commit")
        self.send(1, "Practice sheet")
        self.send(1, "!subject 1")

        with self.session_factory() as session:
            group = session.get(ClassGroup, "class-a")
            subject = session.scalar(select(Subject).where(Subject.name == "Algebra"))
            task = session.scalar(select(Task).where(Task.name == "Practice sheet"))
            admin = session.get(User, 1)

            self.assertIsNotNone(group)
            self.assertTrue(admin.is_admin)
            self.assertIsNotNone(subject)
            self.assertEqual(["501"], json.loads(task.material_ids))
        self.assertFalse(any("ошибка" in item["text"].lower() for item in self.transport.messages))

    def test_creation_and_assignment_flows_can_be_cancelled_at_each_step(self):
        self.send(1)
        self.send(1, "!create_group")
        self.assertEqual("!menu", self.transport.messages[-1]["buttons"][0][0].action)
        self.send(1, "class-a")
        self.assertEqual("!menu", self.transport.messages[-1]["buttons"][0][0].action)
        self.send(1, "!menu")
        with self.session_factory() as session:
            self.assertIsNone(session.get(ClassGroup, "class-a"))

        self.send(1, "!create_subject")
        self.assertEqual("!menu", self.transport.messages[-1]["buttons"][0][0].action)
        self.send(1, "!menu")

        with self.session_factory.begin() as session:
            service = ClassroomService(session)
            service.create_group("class-a", "secret")
            subject = service.create_subject("Algebra")
            service.add_subject_to_group("class-a", subject.id)
            task = service.create_task(subject.id, "Exercises", [])
            task_id = task.id

        self.send(1, "!create_task")
        self.assertEqual("!menu", self.transport.messages[-1]["buttons"][0][1].action)
        self.send(1, "!commit")
        self.assertEqual("!menu", self.transport.messages[-1]["buttons"][0][0].action)
        self.send(1, "A new task")
        self.assertIn(
            "!menu",
            {button.action for row in self.transport.messages[-1]["buttons"] for button in row},
        )
        self.send(1, "!menu")

        self.send(1, "!control_group class-a")
        self.send(1, "!sign_task class-a")
        self.assertIn(
            "!control_group class-a",
            {button.action for row in self.transport.messages[-1]["buttons"] for button in row},
        )
        self.send(1, "!sign_task class-a {}".format(task_id))
        self.assertIn(
            "!control_group class-a",
            {button.action for row in self.transport.messages[-1]["buttons"] for button in row},
        )
        self.send(1, "!control_group class-a")
        with self.session_factory() as session:
            self.assertEqual("", session.get(User, 1).state)

    def test_student_can_cancel_submission_after_adding_a_file(self):
        with self.session_factory.begin() as session:
            service = ClassroomService(session)
            service.create_group("class-a", "secret")
            service.register(42, "class-a", "secret")
            subject = service.create_subject("Algebra")
            service.add_subject_to_group("class-a", subject.id)
            task = service.create_task(subject.id, "Exercises", [])
            assignment = service.assign_task("class-a", task.id)
            assignment_id = assignment.id

        self.send(42, "!send {}".format(assignment_id))
        self.send(42, message_id=501)
        self.assertIn(
            "!menu",
            {button.action for row in self.transport.messages[-1]["buttons"] for button in row},
        )
        self.send(42, "!menu")

        with self.session_factory() as session:
            service = ClassroomService(session)
            student = service.user(42)
            self.assertEqual("", student.state)
            self.assertIsNone(service.submission(student, assignment_id))

    def test_admin_menu_has_inline_shortcuts_and_expanded_management(self):
        self.send(1)
        menu = self.transport.messages[-1]
        self.assertTrue(menu["inline"])
        self.assertEqual(
            {
                "!create_task",
                "!subjects",
                "!control_group",
                "!control_subject",
                "!control_tasks",
            },
            {button.action for row in menu["buttons"] for button in row},
        )

        self.send(1, "!create_task")
        self.send(1, message_id=501)
        self.assertEqual(
            "!commit",
            self.transport.messages[-1]["buttons"][0][0].action,
        )
        self.assertIn("завершить загрузку", self.transport.messages[-1]["text"].lower())
        self.send(1, "!control")
        control = self.transport.messages[-1]
        self.assertTrue(control["inline"])
        self.assertEqual(
            {
                "!control_group",
                "!control_subject",
                "!control_tasks",
            },
            {button.action for button in control["buttons"][-1]},
        )
        self.send(1, "!preview")
        with self.session_factory() as session:
            self.assertEqual("", session.get(User, 1).state)

    def test_management_lists_prioritize_add_and_mark_pending_reviews(self):
        with self.session_factory.begin() as session:
            service = ClassroomService(session)
            service.create_group("class-a", "secret")
            for index in range(8):
                service.create_group("zz-group-{}".format(index), "secret")
            service.ensure_user(1, is_admin=True)
            service.register(42, "class-a", "secret")
            subject = service.create_subject("Algebra")
            for index in range(8):
                service.create_subject("Subject {}".format(index))
            service.add_subject_to_group("class-a", subject.id)
            task = service.create_task(subject.id, "Exercises", [])
            for index in range(8):
                service.create_task(subject.id, "Extra {}".format(index), [])
            assignment = service.assign_task("class-a", task.id)
            service.submit_files(service.user(42), assignment.id, ["501"])
            assignment_id = assignment.id
            task_id = task.id
            subject_id = subject.id

        self.send(1)
        admin_menu = self.transport.messages[-1]["buttons"]
        self.assertEqual("Проверить задание", admin_menu[0][0].label)
        self.assertEqual("positive", admin_menu[0][0].color)
        self.assertEqual("primary", admin_menu[1][0].color)
        self.assertEqual("secondary", admin_menu[2][0].color)

        self.send(1, "!control_group")
        groups = self.transport.messages[-1]["buttons"]
        self.assertEqual("Добавить группу", groups[0][0].label)
        self.assertEqual("primary", groups[0][0].color)
        self.assertEqual("positive", next(row[0].color for row in groups if row[0].action == "!control_group class-a"))
        self.assertIn("!control_group-goto_1", {button.action for row in groups for button in row})
        self.assertEqual("!menu", groups[-1][0].action)

        self.send(1, "!control_subject")
        subjects = self.transport.messages[-1]["buttons"]
        self.assertEqual("Добавить предмет", subjects[0][0].label)
        self.assertEqual("secondary", next(row[0].color for row in subjects if row[0].action.startswith("!esubject ")))
        self.assertIn("!control_subject-goto_1", {button.action for row in subjects for button in row})
        self.assertEqual("!menu", subjects[-1][0].action)

        self.send(1, "!control_tasks")
        tasks = self.transport.messages[-1]["buttons"]
        self.assertEqual("Добавить задание", tasks[0][0].label)
        task_button = next(
            button
            for row in tasks
            for button in row
            if button.action == "!control_task {} {}".format(subject_id, task_id)
        )
        self.assertEqual("positive", task_button.color)
        self.assertIn("!control_tasks-goto_1", {button.action for row in tasks for button in row})
        self.assertEqual("!menu", tasks[-1][0].action)

        with self.session_factory.begin() as session:
            service = ClassroomService(session)
            service.review_submission(42, assignment_id, 2)
        self.send(1, "!menu")
        self.assertEqual("primary", self.transport.messages[-1]["buttons"][0][0].color)
        self.send(1, "!control_group")
        self.assertEqual(
            "secondary",
            next(
                button.color
                for row in self.transport.messages[-1]["buttons"]
                for button in row
                if button.action == "!control_group class-a"
            ),
        )
        self.send(1, "!control_tasks")
        self.assertEqual(
            "secondary",
            next(
                button.color
                for row in self.transport.messages[-1]["buttons"]
                for button in row
                if button.action == "!control_task {} {}".format(subject_id, task_id)
            ),
        )

    def test_group_subject_screen_can_create_and_then_assign_a_subject(self):
        with self.session_factory.begin() as session:
            service = ClassroomService(session)
            service.create_group("class-a", "secret")
            service.ensure_user(1, is_admin=True)

        self.send(1, "!sign_subject class-a")
        empty_screen = self.transport.messages[-1]
        empty_buttons = {
            button.action: button
            for row in empty_screen["buttons"]
            for button in row
        }
        self.assertEqual("primary", empty_buttons["!create_subject_group class-a"].color)
        self.assertEqual("negative", empty_buttons["!control_group class-a"].color)

        self.send(1, "!create_subject_group class-a")
        self.send(1, "Algebra")
        selection = self.transport.messages[-1]
        self.assertIn("Предмет создан: Algebra", selection["text"])
        self.assertIn("1. Algebra", selection["text"])
        subject_button = next(
            button
            for row in selection["buttons"]
            for button in row
            if button.action.startswith("!sign_subject class-a ")
        )
        self.assertEqual("1", subject_button.label)
        self.assertEqual("positive", subject_button.color)

        self.send(1, subject_button.action)
        group_menu = self.transport.messages[-1]
        self.assertIn("Предмет добавлен в группу.", group_menu["text"])
        self.assertIn("Группа: class-a", group_menu["text"])
        self.assertIn(
            "!sign_task class-a",
            {button.action for row in group_menu["buttons"] for button in row},
        )
        with self.session_factory() as session:
            subject_id = session.scalar(select(Subject.id).where(Subject.name == "Algebra"))
            self.assertEqual(
                ["Algebra"],
                [
                    subject.name
                    for subject in ClassroomService(session).subjects_for_group("class-a")
                ],
            )

        self.send(1, "!unsign_subject class-a {}".format(subject_id))
        group_menu = self.transport.messages[-1]
        self.assertIn("Предмет удалён из группы.", group_menu["text"])
        self.assertIn("Группа: class-a", group_menu["text"])

    def test_group_task_selection_uses_numbered_buttons_and_paginates(self):
        with self.session_factory.begin() as session:
            service = ClassroomService(session)
            service.create_group("class-a", "secret")
            service.ensure_user(1, is_admin=True)
            subject = service.create_subject("Algebra")
            service.add_subject_to_group("class-a", subject.id)
            for index in range(9):
                service.create_task(subject.id, "Exercise {}".format(index + 1), [])

        self.send(1, "!sign_task class-a")
        first_page = self.transport.messages[-1]
        self.assertIn("1. Exercise 1", first_page["text"])
        self.assertIn("8. Exercise 8", first_page["text"])
        self.assertNotIn("9. Exercise 9", first_page["text"])
        self.assertIn(
            "!sign_task class-a-goto_1",
            {button.action for row in first_page["buttons"] for button in row},
        )
        numbered_buttons = [
            button
            for row in first_page["buttons"]
            for button in row
            if button.label.isdigit()
        ]
        self.assertEqual([str(index) for index in range(1, 9)], [item.label for item in numbered_buttons])

        self.send(1, "!sign_task class-a-goto_1")
        second_page = self.transport.messages[-1]
        self.assertIn("1. Exercise 9", second_page["text"])
        self.assertEqual(
            ["1"],
            [
                button.label
                for row in second_page["buttons"]
                for button in row
                if button.label.isdigit()
            ],
        )

    def test_admin_can_assign_task_without_deadline_and_preview_student_view(self):
        with self.session_factory.begin() as session:
            service = ClassroomService(session)
            service.create_group("class-a", "secret")
            service.ensure_user(1, is_admin=True)
            subject = service.create_subject("Algebra")
            service.add_subject_to_group("class-a", subject.id)
            task = service.create_task(subject.id, "Exercises", ["501"])
            task_id = task.id

        self.send(1, "!sign_task class-a")
        self.send(1, "!sign_task class-a {}".format(task_id))
        self.send(1, "!skip_due_date")
        group_menu = self.transport.messages[-1]
        self.assertIn("Задание назначено группе class-a без срока сдачи.", group_menu["text"])
        self.assertIn("Группа: class-a", group_menu["text"])

        with self.session_factory() as session:
            service = ClassroomService(session)
            assignment = service.assignments_for_group("class-a")[0]
            assignment_id = assignment.id
            self.assertIsNone(assignment.due_at)

        self.send(1, "!preview")
        self.send(1, "!preview_group class-a")
        self.send(1, "!preview_assignment {}".format(assignment_id))

        preview = self.transport.messages[-1]
        self.assertIn("Предпросмотр для группы: class-a", preview["text"])
        self.assertIn("Срок выполнения: без срока", preview["text"])
        self.assertEqual(["501"], preview["forward_ids"])

        self.send(1, "!unsign_task class-a")
        task_button = next(
            button
            for row in self.transport.messages[-1]["buttons"]
            for button in row
            if button.label == "1"
        )
        self.send(1, task_button.action)
        group_menu = self.transport.messages[-1]
        self.assertIn("Задание снято с группы.", group_menu["text"])
        self.assertIn("Группа: class-a", group_menu["text"])

    def test_preview_submission_is_simulated_and_not_saved(self):
        with self.session_factory.begin() as session:
            service = ClassroomService(session)
            service.create_group("class-a", "secret")
            service.ensure_user(1, is_admin=True)
            subject = service.create_subject("Algebra")
            service.add_subject_to_group("class-a", subject.id)
            task = service.create_task(subject.id, "Exercises", [])
            assignment = service.assign_task("class-a", task.id)
            assignment_id = assignment.id

        self.send(1, "!preview_send {}".format(assignment_id))
        self.send(1, message_id=900)
        self.send(1, "!preview_commit")

        result = self.transport.messages[-1]
        self.assertIn("не сохранено", result["text"])
        self.assertEqual(["900"], result["forward_ids"])
        with self.session_factory() as session:
            service = ClassroomService(session)
            self.assertIsNone(service.submission(service.user(1), assignment_id))
            self.assertEqual("", service.user(1).state)

    def test_empty_lists_explain_why_they_are_empty(self):
        with self.session_factory.begin() as session:
            service = ClassroomService(session)
            service.create_group("class-a", "secret")
            service.ensure_user(1, is_admin=True)
            service.create_subject("Algebra")

        self.send(1, "!subject 1")
        self.assertIn("пока нет групп", self.transport.messages[-1]["text"])
        self.assertTrue(self.transport.messages[-1]["buttons"])

        self.send(1, "!preview_group class-a")
        self.assertIn("пока нет назначенных заданий", self.transport.messages[-1]["text"])

    def test_admin_delete_group_requires_confirmation_and_detaches_users(self):
        with self.session_factory.begin() as session:
            service = ClassroomService(session)
            service.create_group("class-a", "secret")
            service.ensure_user(1, is_admin=True)
            service.register(42, "class-a", "secret")

        self.send(1, "!delete_group class-a")
        confirmation = self.transport.messages[-1]
        self.assertIn("Удалить группу", confirmation["text"])
        self.assertIn(
            "!confirm_delete_group class-a",
            {button.action for row in confirmation["buttons"] for button in row},
        )

        self.send(1, "!confirm_delete_group class-a")

        with self.session_factory() as session:
            self.assertIsNone(session.get(ClassGroup, "class-a"))
            student = session.scalar(
                select(User).where(User.platform == "vk", User.platform_user_id == 42)
            )
            self.assertIsNotNone(student)
            self.assertIsNone(student.group_code)

    def test_admin_delete_subject_requires_confirmation_and_removes_related_objects(self):
        with self.session_factory.begin() as session:
            service = ClassroomService(session)
            service.ensure_user(1, is_admin=True)
            service.create_group("class-a", "secret")
            subject = service.create_subject("Algebra")
            service.add_subject_to_group("class-a", subject.id)
            task = service.create_task(subject.id, "Exercises", [])
            service.assign_task("class-a", task.id)
            subject_id = subject.id

        self.send(1, "!delete_subject {}".format(subject_id))
        confirmation = self.transport.messages[-1]
        self.assertIn("Удалить предмет", confirmation["text"])
        self.assertIn(
            "!confirm_delete_subject {}".format(subject_id),
            {button.action for row in confirmation["buttons"] for button in row},
        )

        self.send(1, "!confirm_delete_subject {}".format(subject_id))

        with self.session_factory() as session:
            self.assertIsNone(session.get(Subject, subject_id))
            self.assertIsNone(session.scalar(select(Task).where(Task.subject_id == subject_id)))

    def test_unknown_commands_show_the_correct_menu(self):
        with self.session_factory.begin() as session:
            service = ClassroomService(session)
            service.create_group("class-a", "secret")
            service.register(42, "class-a", "secret")
        self.send(1)
        self.send(1, "!not_a_command")
        self.assertIn("Неизвестная команда", self.transport.messages[-1]["text"])
        self.assertTrue(self.transport.messages[-1]["inline"])

        self.send(42, "привет")
        self.assertIn("меню", self.transport.messages[-1]["text"].lower())

        self.send(42, "!not_a_command")
        self.assertIn("Неизвестная команда", self.transport.messages[-1]["text"])
        self.assertTrue(self.transport.messages[-1]["buttons"])

    def test_registration_command_uses_group_password(self):
        self.send(1)
        self.send(1, "!create_group")
        self.send(1, "class-a")
        self.send(1, "group-password")
        self.send(2, "!register class-a group-password")

        with self.session_factory() as session:
            student = session.get(User, 2)
            self.assertEqual("class-a", student.group_code)
        self.assertIn("Добро пожаловать!", self.transport.messages[-1]["text"])

    def test_student_subject_and_submission_commands_use_platform_identity(self):
        with self.session_factory.begin() as session:
            service = ClassroomService(session)
            service.create_group("class-a", "secret")
            service.register(42, "class-a", "secret")
            subject = service.create_subject("Algebra")
            service.add_subject_to_group("class-a", subject.id)
            task = service.create_task(subject.id, "Exercises", [])
            assignment = service.assign_task(
                "class-a", task.id, datetime(2026, 12, 31, 23, 59)
            )
            subject_id = subject.id
            assignment_id = assignment.id

        self.send(42, "!subject {}".format(subject_id))
        self.assertIn("1. Exercises", self.transport.messages[-1]["text"])
        self.assertEqual(
            "1",
            self.transport.messages[-1]["buttons"][0][0].label,
        )
        self.assertEqual(42, self.transport.messages[-1]["user_id"])

        self.send(42, "!send {}".format(assignment_id))
        self.assertIn("Отправляйте сообщения с решением", self.transport.messages[-1]["text"])
        self.assertEqual(42, self.transport.messages[-1]["user_id"])

    def test_admin_review_loads_submission_by_platform_user(self):
        with self.session_factory.begin() as session:
            service = ClassroomService(session)
            service.create_group("class-a", "secret")
            service.ensure_user(1, is_admin=True)
            service.register(42, "class-a", "secret")
            subject = service.create_subject("Algebra")
            service.add_subject_to_group("class-a", subject.id)
            task = service.create_task(subject.id, "Exercises", [])
            assignment = service.assign_task(
                "class-a", task.id, datetime(2026, 12, 31, 23, 59)
            )
            service.submit_files(service.user(42), assignment.id, ["501"])
            subject_id = subject.id
            assignment_id = assignment.id

        self.send(1, "!review 42 {} {}".format(subject_id, assignment_id))

        self.assertIn("Студент vk 42", self.transport.messages[-1]["text"])
        self.assertEqual(["501"], self.transport.messages[-1]["forward_ids"])


if __name__ == "__main__":
    unittest.main()
