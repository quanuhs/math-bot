import json
import logging
import re
import shlex
from datetime import datetime

from .keyboards import button, list_keyboard, numbered_list_text
from .services import ClassroomService


logger = logging.getLogger(__name__)

STATUS_TEXT = {
    0: "📝 не выполнено",
    1: "📨 отправлено",
    2: "✅ принято без замечаний",
    3: "😓 принято с замечанием",
}


class BotHandler:
    """Command and conversation flow, independent of the messaging platform."""

    def __init__(self, session_factory, transport, admin_ids):
        self.session_factory = session_factory
        self.transport = transport
        self.admin_ids = set(admin_ids)
        self.platform = getattr(transport, "platform", "vk")

    def handle(self, message):
        user_id = message.get("user_id")
        if user_id is None:
            logger.warning("Ignoring inbound event without a user id")
            return
        user_id = int(user_id)
        text = self._request_text(message)
        command, params, page = self._parse_command(text)

        try:
            with self.session_factory.begin() as session:
                service = ClassroomService(session)
                user = service.user(user_id, self.platform)
                if user is None:
                    if user_id in self.admin_ids:
                        user = service.ensure_user(user_id, is_admin=True, platform=self.platform)
                        self._admin_menu(service, user_id, "Панель администратора")
                        return
                    self._register_or_prompt(service, user_id, text)
                    return

                if user_id in self.admin_ids:
                    user.is_admin = True
                if user.is_admin:
                    self._handle_admin(service, user, message, text, command, params, page)
                else:
                    self._handle_student(service, user, message, text, command, params, page)
        except ValueError as error:
            self.transport.send(user_id, "⚠ {}".format(error))
        except Exception:
            logger.exception("Failed to handle message from VK user %s", user_id)
            self.transport.send(user_id, "Произошла ошибка. Попробуйте ещё раз или сообщите администратору.")

    def _register_or_prompt(self, service, user_id, text):
        parts = text.strip().split(maxsplit=2)
        if len(parts) == 3 and parts[0].lower() == "!register":
            if service.register(user_id, parts[1], parts[2], platform=self.platform):
                self._menu(user_id, "Добро пожаловать!")
            else:
                self.transport.send(user_id, "🚫 Неправильный логин и/или пароль.")
            return
        self.transport.send(user_id, "Для регистрации отправьте: !register <логин группы> <пароль>")

    def _handle_student(self, service, user, message, text, command, params, page):
        if command == "!menu":
            service.set_state(user)
            self._menu(user.platform_user_id, "Возвращаем вас в меню.")
            return
        if not command:
            if user.state == "submitting":
                message_id = message.get("message_id")
                if message_id is not None:
                    data = service.state_data(user)
                    data.setdefault("file_ids", []).append(str(message_id))
                    service.set_state(user, "submitting", data)
                    self.transport.send(
                        user.platform_user_id,
                        "Сообщение принято.",
                        [[
                            button("Сохранить и отправить", "!commit", "positive"),
                            button("Отмена", "!menu", "negative"),
                        ]],
                        forward_ids=[message_id],
                    )
                else:
                    self.transport.send(
                        user.platform_user_id,
                        "Не удалось получить id сообщения. Отправьте его ещё раз.",
                        [[button("Отмена", "!menu", "negative")]],
                    )
            else:
                self._menu(user.platform_user_id, "Выберите действие в меню.")
            return

        if command == "!subjects":
            subjects = service.subjects_for_user(user)
            if not subjects:
                self._send_empty_list(user.platform_user_id, "У вас пока нет доступных предметов.")
                return
            items = [{"id": item.id, "name": item.name} for item in subjects]
            self.transport.send(
                user.platform_user_id,
                "Список предметов:\n{}".format(numbered_list_text(items, page)),
                list_keyboard(
                    items,
                    "!subject",
                    page,
                    page_action="!subjects",
                    numbered=True,
                ),
            )
        elif command == "!subject" and len(params) == 1:
            assignments = service.assignments_for_user(user, params[0])
            if not assignments:
                self._send_empty_list(
                    user.platform_user_id,
                    "По этому предмету пока нет заданий.",
                )
                return
            items = [
                {"id": item.id, "name": "{} · {}".format(item.task.name, self._due_text(item.due_at))}
                for item in assignments
            ]
            self.transport.send(
                user.platform_user_id,
                "Задания по предмету:\n{}".format(numbered_list_text(items, page)),
                list_keyboard(
                    items,
                    "!task",
                    page,
                    page_action="!subject {}".format(params[0]),
                    numbered=True,
                ),
            )
        elif command == "!task" and len(params) == 1:
            self._show_student_assignment(service, user, int(params[0]))
        elif command == "!send" and len(params) == 1:
            assignment = service.assignment(params[0])
            if assignment.group_code != user.group_code:
                raise ValueError("Это задание не назначено вашей группе.")
            service.set_state(user, "submitting", {"assignment_id": assignment.id, "file_ids": []})
            self.transport.send(
                user.platform_user_id,
                "Отправляйте сообщения с решением, затем нажмите «Сохранить и отправить».",
                [[button("Сохранить и отправить", "!commit", "positive"), button("Отмена", "!menu", "negative")]],
            )
        elif command == "!commit" and user.state == "submitting":
            data = service.state_data(user)
            file_ids = data.get("file_ids", [])
            if not file_ids:
                self.transport.send(
                    user.platform_user_id,
                    "Сначала отправьте хотя бы одно сообщение с решением.",
                    [[button("Отмена", "!menu", "negative")]],
                )
                return
            service.submit_files(user, data["assignment_id"], file_ids)
            service.set_state(user)
            self._menu(user.platform_user_id, "Решение отправлено.")
        elif command == "!see" and len(params) == 1:
            self._show_student_submission(service, user, int(params[0]))
        elif command == "!delete":
            service.set_state(user)
            session = service.session
            session.delete(user)
            self.transport.send(user.platform_user_id, "Профиль удалён.")
        else:
            self._menu(user.platform_user_id, "Неизвестная команда. Вот ваше меню.")

    def _show_student_assignment(self, service, user, assignment_id):
        assignment = service.assignment(assignment_id)
        if assignment.group_code != user.group_code:
            raise ValueError("Это задание не назначено вашей группе.")
        submission = service.submission(user, assignment_id)
        status = STATUS_TEXT[submission.status] if submission else STATUS_TEXT[0]
        files = json.loads(assignment.task.material_ids or "[]")
        rows = [[button("Отправить решение", "!send {}".format(assignment_id), "positive")]]
        if submission and submission.file_ids != "[]":
            rows.append([button("Посмотреть отправленное", "!see {}".format(assignment_id))])
        text = (
            "Предмет: {subject}\nЗадание: {name}\nСтатус: {status}\n"
            "Срок выполнения: {due}".format(
                subject=assignment.task.subject.name,
                name=assignment.task.name,
                status=status,
                due=self._due_text(assignment.due_at),
            )
        )
        self.transport.send(user.platform_user_id, text, rows, forward_ids=files or None)

    def _show_student_submission(self, service, user, assignment_id):
        assignment = service.assignment(assignment_id)
        if assignment.group_code != user.group_code:
            raise ValueError("Это задание не назначено вашей группе.")
        submission = service.submission(user, assignment_id)
        if submission is None or submission.file_ids == "[]":
            raise ValueError("Для этого задания пока нет отправленного решения.")
        self.transport.send(
            user.platform_user_id,
            "Ваше решение.",
            [[button("Дополнить решение", "!send {}".format(assignment_id), "positive")]],
            forward_ids=json.loads(submission.file_ids),
        )

    def _handle_admin(self, service, user, message, text, command, params, page):
        user_id = user.platform_user_id
        if command == "!menu":
            service.set_state(user)
            self._admin_menu(service, user_id, "Панель администратора")
            return

        if user.state:
            if self._handle_admin_state(service, user, message, text, command, params, page):
                return
            if command in {
                "!subjects",
                "!preview",
                "!create",
                "!create_group",
                "!create_subject",
                "!create_task",
                "!control",
                "!control_group",
                "!control_subject",
                "!control_tasks",
                "!esubject",
                "!control_task",
                "!preview_assignment",
                "!create_subject_group",
            }:
                service.set_state(user)

        if command == "!subjects":
            subjects = service.subjects()
            if not subjects:
                self._send_empty_list(user_id, "Пока нет предметов для проверки.")
                return
            items = [{"id": subject.id, "name": subject.name} for subject in subjects]
            self.transport.send(
                user_id,
                "Выберите предмет для проверки:\n{}".format(
                    numbered_list_text(items, page)
                ),
                list_keyboard(
                    items,
                    "!subject",
                    page,
                    page_action="!subjects",
                    numbered=True,
                ),
            )
        elif command == "!subject" and len(params) == 1:
            groups = service.groups_for_subject(params[0])
            if not groups:
                self._send_empty_list(
                    user_id,
                    "По этому предмету пока нет групп.",
                )
                return
            items = [
                {
                    "id": group.code,
                    "name": group.code,
                    "color": (
                        "positive"
                        if service.has_submissions_to_review(group_code=group.code)
                        else "secondary"
                    ),
                }
                for group in groups
            ]
            self.transport.send(
                user_id,
                "Группы по предмету:",
                list_keyboard(
                    items,
                    "!group {}".format(params[0]),
                    page,
                    page_action="!subject {}".format(params[0]),
                    color_key="color",
                ),
            )
        elif command == "!group" and len(params) == 2:
            students = service.students_for_group(params[1])
            if not students:
                self._send_empty_list(
                    user_id,
                    "В группе {} пока нет студентов.".format(params[1]),
                )
                return
            items = [
                {"id": student.platform_user_id, "name": "ID {}".format(student.platform_user_id)}
                for student in students
            ]
            self.transport.send(
                user_id,
                "Студенты группы {}:".format(params[1]),
                list_keyboard(
                    items,
                    "!student {} {}".format(params[0], params[1]),
                    page,
                    page_action="!group {} {}".format(params[0], params[1]),
                ),
            )
        elif command == "!student" and len(params) == 3:
            student = service.user(params[2], self.platform)
            if student is None or student.group_code != params[1]:
                raise ValueError("Студент не найден в этой группе.")
            assignments = service.assignments_for_user(student, params[0])
            if not assignments:
                self._send_empty_list(
                    user_id,
                    "У этого студента пока нет заданий по предмету.",
                )
                return
            items = []
            for item in assignments:
                status = (service.submission(student, item.id) or _EmptySubmission()).status
                items.append(
                    {
                        "id": item.id,
                        "name": "{} · {}".format(
                            item.task.name, STATUS_TEXT.get(status, STATUS_TEXT[0])
                        ),
                        "color": "positive" if status == 1 else "secondary",
                    }
                )
            self.transport.send(
                user_id,
                "Задания студента {} {}:".format(student.platform, student.platform_user_id),
                list_keyboard(
                    items,
                    "!review {} {}".format(student.platform_user_id, params[0]),
                    page,
                    page_action="!student {} {} {}".format(params[0], params[1], student.platform_user_id),
                    color_key="color",
                ),
            )
        elif command == "!review" and len(params) == 3:
            self._show_review(service, user_id, int(params[0]), int(params[2]))
        elif command == "!preview":
            groups = service.groups()
            if not groups:
                self._send_empty_list(user_id, "Пока нет групп для предпросмотра.")
                return
            items = [
                {
                    "id": group.code,
                    "name": group.code,
                    "color": (
                        "positive"
                        if service.has_submissions_to_review(group_code=group.code)
                        else "secondary"
                    ),
                }
                for group in groups
            ]
            self.transport.send(
                user_id,
                "Выберите группу для просмотра заданий глазами студента:",
                list_keyboard(
                    items,
                    "!preview_group",
                    page,
                    page_action="!preview",
                    color_key="color",
                ),
            )
        elif command == "!preview_group" and len(params) == 1:
            assignments = service.assignments_for_group(params[0])
            if not assignments:
                self._send_empty_list(
                    user_id,
                    "В группе {} пока нет назначенных заданий.".format(params[0]),
                )
                return
            items = [
                {
                    "id": assignment.id,
                    "name": "{} · {}".format(
                        assignment.task.name, self._due_text(assignment.due_at)
                    ),
                    "color": (
                        "positive"
                        if service.has_submissions_to_review(assignment_id=assignment.id)
                        else "secondary"
                    ),
                }
                for assignment in assignments
            ]
            self.transport.send(
                user_id,
                "Выберите задание группы {}:\n{}".format(
                    params[0], numbered_list_text(items, page)
                ),
                list_keyboard(
                    items,
                    "!preview_assignment",
                    page,
                    page_action="!preview_group {}".format(params[0]),
                    color_key="color",
                    numbered=True,
                ),
            )
        elif command == "!preview_assignment" and len(params) == 1:
            assignment = service.assignment(params[0])
            text = (
                "Предпросмотр для группы: {group}\nПредмет: {subject}\n"
                "Задание: {name}\nСрок выполнения: {due}".format(
                    group=assignment.group_code,
                    subject=assignment.task.subject.name,
                    name=assignment.task.name,
                    due=self._due_text(assignment.due_at),
                )
            )
            self.transport.send(
                user_id,
                text,
                [
                    [button("Отправить решение (тест)", "!preview_send {}".format(assignment.id), "positive")],
                    [button("Назад к заданиям группы", "!preview_group {}".format(assignment.group_code), "negative")],
                ],
                forward_ids=json.loads(assignment.task.material_ids or "[]") or None,
            )
        elif command == "!preview_send" and len(params) == 1:
            assignment = service.assignment(params[0])
            service.set_state(
                user,
                "preview_submitting",
                {"assignment_id": assignment.id, "file_ids": []},
            )
            self.transport.send(
                user_id,
                "Тестовый режим: отправьте сообщения с решением и нажмите «Завершить тестовую отправку». Ничего не попадёт на проверку.",
                [[
                    button("Завершить тестовую отправку", "!preview_commit", "positive"),
                    button("Отмена", "!preview_assignment {}".format(assignment.id), "negative"),
                ]],
            )
        elif command in ("!accept", "!decline") and len(params) == 2:
            status = 2 if command == "!accept" else 0
            service.review_submission(params[0], params[1], status, platform=self.platform)
            self._admin_menu(
                service,
                user_id,
                "Решение {}.".format("принято" if status == 2 else "отклонено"),
            )
        elif command == "!create":
            self.transport.send(
                user_id,
                "Создание учебных материалов:",
                [
                    [button("Создать задание", "!create_task"), button("Создать группу", "!create_group")],
                    [button("Создать предмет", "!create_subject")],
                    [button("Назад", "!menu", "negative")],
                ],
            )
        elif command == "!create_group":
            service.set_state(user, "create_group_code", {})
            self.transport.send(
                user_id,
                "Введите название (логин) новой группы.",
                [[button("Отмена", "!menu", "negative")]],
            )
        elif command == "!create_subject":
            service.set_state(user, "create_subject", {})
            self.transport.send(
                user_id,
                "Введите название нового предмета (не короче 3 символов).",
                [[button("Отмена", "!menu", "negative")]],
            )
        elif command == "!create_subject_group" and len(params) == 1:
            if service.group(params[0]) is None:
                raise ValueError("Group not found.")
            service.set_state(user, "create_subject", {"group_code": params[0]})
            self.transport.send(
                user_id,
                "Введите название нового предмета (не короче 3 символов).",
                [[button("Отмена", "!menu", "negative")]],
            )
        elif command == "!create_task":
            service.set_state(user, "create_task_materials", {"material_ids": []})
            self.transport.send(
                user_id,
                "Отправьте материалы задания. Когда закончите, нажмите кнопку ниже.",
                [[
                    button("Завершить загрузку", "!commit", "positive"),
                    button("Отмена", "!menu", "negative"),
                ]],
            )
        elif command == "!control":
            self._admin_menu(service, user_id, "Панель администратора")
        elif command == "!control_group":
            if len(params) == 1:
                self._group_controls(service, user_id, params[0])
            else:
                groups = service.groups()
                items = [
                    {
                        "id": group.code,
                        "name": group.code,
                        "color": (
                            "positive"
                            if service.has_submissions_to_review(group_code=group.code)
                            else "secondary"
                        ),
                    }
                    for group in groups
                ]
                keyboard = [[button("Добавить группу", "!create_group", "primary")]]
                keyboard.extend(
                    list_keyboard(
                        items,
                        "!control_group",
                        page,
                        page_action="!control_group",
                        color_key="color",
                    )
                )
                keyboard.append([button("Отмена", "!menu", "negative")])
                self.transport.send(
                    user_id,
                    "Все группы:",
                    keyboard,
                )
        elif command == "!delete_group":
            if len(params) == 1:
                code = params[0]
                if service.group(code) is None:
                    raise ValueError("Group not found.")
                self.transport.send(
                    user_id,
                    "Удалить группу {}? Все её назначения будут удалены, а студенты будут отвязаны от группы.".format(code),
                    [
                        [button("Да, удалить группу", "!confirm_delete_group {}".format(code), "negative")],
                        [button("Отмена", "!control_group {}".format(code), "negative")],
                    ],
                )
            else:
                groups = service.groups()
                if not groups:
                    self._send_empty_list(user_id, "Пока нет групп для удаления.")
                    return
                items = [{"id": group.code, "name": group.code} for group in groups]
                self.transport.send(
                    user_id,
                    "Выберите группу для удаления:",
                    list_keyboard(items, "!delete_group", page, page_action="!delete_group"),
                )
        elif command == "!confirm_delete_group" and len(params) == 1:
            code = service.delete_group(params[0])
            self._admin_menu(service, user_id, "Группа удалена: {}".format(code))
        elif command == "!delete_subject":
            if len(params) == 1:
                subject = service.subject(params[0])
                self.transport.send(
                    user_id,
                    "Удалить предмет «{}»? Вместе с предметом будут удалены все его задания и назначения.".format(subject.name),
                    [
                        [button("Да, удалить предмет", "!confirm_delete_subject {}".format(subject.id), "negative")],
                        [button("Отмена", "!esubject {}".format(subject.id), "negative")],
                    ],
                )
            else:
                subjects = service.subjects()
                if not subjects:
                    self._send_empty_list(user_id, "Пока нет предметов для удаления.")
                    return
                items = [{"id": subject.id, "name": subject.name} for subject in subjects]
                self.transport.send(
                    user_id,
                    "Выберите предмет для удаления:",
                    list_keyboard(items, "!delete_subject", page, page_action="!delete_subject"),
                )
        elif command == "!confirm_delete_subject" and len(params) == 1:
            name = service.delete_subject(params[0])
            self._admin_menu(service, user_id, "Предмет удалён: {}".format(name))
        elif command == "!control_subject":
            subjects = service.subjects()
            items = [{"id": subject.id, "name": subject.name} for subject in subjects]
            keyboard = [[button("Добавить предмет", "!create_subject", "primary")]]
            keyboard.extend(
                list_keyboard(
                    items,
                    "!esubject",
                    page,
                    page_action="!control_subject",
                    numbered=True,
                )
            )
            keyboard.append([button("Отмена", "!menu", "negative")])
            self.transport.send(
                user_id,
                "Предметы:\n{}".format(numbered_list_text(items, page)),
                keyboard,
            )
        elif command == "!control_tasks":
            items = [
                {
                    "id": "{} {}".format(task.subject_id, task.id),
                    "name": "{} · {}".format(task.subject.name, task.name),
                    "color": (
                        "positive"
                        if service.has_submissions_to_review(task_id=task.id)
                        else "secondary"
                    ),
                }
                for task in service.tasks()
            ]
            keyboard = [[button("Добавить задание", "!create_task", "primary")]]
            keyboard.extend(
                list_keyboard(
                    items,
                    "!control_task",
                    page,
                    page_action="!control_tasks",
                    color_key="color",
                    numbered=True,
                )
            )
            keyboard.append([button("Отмена", "!menu", "negative")])
            self.transport.send(
                user_id,
                "Задания:\n{}".format(numbered_list_text(items, page)),
                keyboard,
            )
        elif command == "!sign_subject" and params:
            self._manage_group_subjects(service, user_id, command, params, page)
        elif command == "!unsign_subject" and params:
            self._manage_group_subjects(service, user_id, command, params, page)
        elif command in ("!sign_task", "!unsign_task") and params:
            self._manage_group_tasks(service, user, command, params, page)
        elif command == "!esubject":
            if params:
                tasks = service.tasks_for_subject(params[0])
                subject = service.subject(params[0])
                items = [
                    {
                        "id": task.id,
                        "name": task.name,
                        "color": (
                            "positive"
                            if service.has_submissions_to_review(task_id=task.id)
                            else "secondary"
                        ),
                    }
                    for task in tasks
                ]
                keyboard = [[button("Добавить задание", "!create_task", "primary")]]
                keyboard.extend(
                    list_keyboard(
                        items,
                        "!control_task {}".format(params[0]),
                        page,
                        page_action="!esubject {}".format(params[0]),
                        color_key="color",
                        numbered=True,
                    )
                )
                keyboard.append([button("Удалить предмет", "!delete_subject {}".format(subject.id), "negative")])
                keyboard.append([button("Отмена", "!menu", "negative")])
                self.transport.send(
                    user_id,
                    "Задания:\n{}".format(numbered_list_text(items, page)),
                    keyboard,
                )
            else:
                subjects = service.subjects()
                items = [{"id": subject.id, "name": subject.name} for subject in subjects]
                keyboard = [[button("Добавить предмет", "!create_subject", "primary")]]
                keyboard.extend(
                    list_keyboard(
                        items,
                        "!esubject",
                        page,
                        page_action="!control_subject",
                        numbered=True,
                    )
                )
                keyboard.append([button("Отмена", "!menu", "negative")])
                self.transport.send(
                    user_id,
                    "Предметы:\n{}".format(numbered_list_text(items, page)),
                    keyboard,
                )
        elif command == "!control_task" and len(params) == 2:
            task = service.task(params[1])
            self.transport.send(
                user_id,
                "{} · {}".format(task.subject.name, task.name),
                [[button("Назначить группе", "!control_group")],
                 [button("Удалить предмет", "!delete_subject {}".format(task.subject_id), "negative")]],
                forward_ids=json.loads(task.material_ids or "[]") or None,
            )
        elif command == "!delete":
            service.session.delete(user)
            self.transport.send(user_id, "Профиль удалён.")
        elif command == "!test" and params:
            self.transport.send(user_id, str(self._parse_due_date(" ".join(params))))
        else:
            self._admin_menu(service, user_id, "Неизвестная команда. Вот меню администратора.")

    def _handle_admin_state(self, service, user, message, text, command, params, page):
        data = service.state_data(user)
        user_id = user.platform_user_id
        if user.state == "create_group_code" and not command:
            code = text.strip()
            if not code:
                raise ValueError("Group code cannot be empty.")
            if service.group(code):
                raise ValueError("A group with that code already exists.")
            service.set_state(user, "create_group_password", {"code": code})
            self.transport.send(
                user_id,
                "Теперь введите пароль группы.",
                [[button("Отмена", "!menu", "negative")]],
            )
            return True
        if user.state == "create_group_password" and not command:
            service.create_group(data["code"], text.strip())
            service.set_state(user)
            self._admin_menu(service, user_id, "Группа создана: {}".format(data["code"]))
            return True
        if user.state == "create_subject" and not command:
            subject = service.create_subject(text)
            data = service.state_data(user)
            service.set_state(user)
            group_code = data.get("group_code")
            if group_code:
                self._manage_group_subjects(
                    service,
                    user_id,
                    "!sign_subject",
                    [group_code],
                    0,
                    "Предмет создан: {}".format(subject.name),
                )
            else:
                self._admin_menu(service, user_id, "Предмет создан: {}".format(subject.name))
            return True
        if user.state == "create_task_materials":
            if command == "!commit":
                service.set_state(user, "create_task_name", data)
                self.transport.send(
                    user_id,
                    "Введите название задания.",
                    [[button("Отмена", "!menu", "negative")]],
                )
                return True
            if command:
                return False
            message_id = message.get("message_id")
            if message_id is None:
                self.transport.send(user_id, "Не удалось получить id сообщения. Отправьте материал ещё раз.")
            else:
                data.setdefault("material_ids", []).append(str(message_id))
                service.set_state(user, user.state, data)
                self.transport.send(
                    user_id,
                    "Материал добавлен. Можете отправить ещё или завершить загрузку.",
                    [[
                        button("Завершить загрузку", "!commit", "positive"),
                        button("Отмена", "!menu", "negative"),
                    ]],
                )
            return True
        if user.state == "create_task_name" and not command:
            data["name"] = text.strip()
            if not data["name"]:
                raise ValueError("Task name cannot be empty.")
            service.set_state(user, "create_task_subject", data)
            subjects = service.subjects()
            items = [{"id": subject.id, "name": subject.name} for subject in subjects]
            keyboard = list_keyboard(
                items,
                "!subject",
                page,
                page_action="!subject",
                numbered=True,
            )
            keyboard.append([button("Отмена", "!menu", "negative")])
            self.transport.send(
                user_id,
                "Название сохранено. Выберите предмет для задания:\n{}".format(
                    numbered_list_text(items, page)
                ),
                keyboard,
            )
            return True
        if user.state == "create_task_subject" and command == "!subject" and len(params) == 1:
            task = service.create_task(params[0], data["name"], data.get("material_ids", []))
            service.set_state(user)
            self._admin_menu(service, user_id, "Задание создано: {}".format(task.name))
            return True
        if user.state == "create_task_subject" and command == "!subject" and not params:
            subjects = service.subjects()
            if not subjects:
                self._send_empty_list(
                    user_id,
                    "Сначала создайте предмет, затем добавьте задание.",
                )
                return True
            items = [{"id": subject.id, "name": subject.name} for subject in subjects]
            keyboard = list_keyboard(
                items,
                "!subject",
                page,
                page_action="!subject",
                numbered=True,
            )
            keyboard.append([button("Отмена", "!menu", "negative")])
            self.transport.send(
                user_id,
                "Выберите предмет:\n{}".format(numbered_list_text(items, page)),
                keyboard,
            )
            return True
        if user.state == "set_due_date" and not command:
            due_at = self._parse_due_date(text.strip())
            if due_at is None:
                self.transport.send(
                    user_id,
                    "Неверная дата. Используйте дд.мм.гггг чч:мм или пропустите срок.",
                    [[
                        button("Без срока", "!skip_due_date"),
                        button(
                            "Отмена",
                            "!control_group {}".format(data["group_code"]),
                            "negative",
                        ),
                    ]],
                )
                return True
            assignment = service.assign_task(data["group_code"], data["task_id"], due_at)
            service.set_state(user)
            self._group_controls(
                service,
                user_id,
                assignment.group_code,
                "Задание назначено группе {}.".format(assignment.group_code),
            )
            return True
        if user.state == "set_due_date" and command == "!skip_due_date":
            assignment = service.assign_task(data["group_code"], data["task_id"])
            service.set_state(user)
            self._group_controls(
                service,
                user_id,
                assignment.group_code,
                "Задание назначено группе {} без срока сдачи.".format(
                    assignment.group_code
                ),
            )
            return True
        if user.state == "preview_submitting":
            if command == "!preview_commit":
                file_ids = data.get("file_ids", [])
                if not file_ids:
                    self.transport.send(
                        user_id,
                        "Сначала отправьте хотя бы одно сообщение с решением.",
                        [[
                            button(
                                "Завершить тестовую отправку",
                                "!preview_commit",
                                "positive",
                            ),
                            button(
                                "Отмена",
                                "!preview_assignment {}".format(data["assignment_id"]),
                                "negative",
                            ),
                        ]],
                    )
                    return True
                service.set_state(user)
                self.transport.send(
                    user_id,
                    "Тестовая отправка завершена. Решение не сохранено и не отправлено на проверку.",
                    [[
                        button(
                            "Вернуться к заданию",
                            "!preview_assignment {}".format(data["assignment_id"]),
                        )
                    ]],
                    forward_ids=file_ids,
                )
                return True
            if not command:
                message_id = message.get("message_id")
                if message_id is None:
                    self.transport.send(
                        user_id,
                        "Не удалось получить id сообщения. Отправьте его ещё раз.",
                    )
                else:
                    data.setdefault("file_ids", []).append(str(message_id))
                    service.set_state(user, user.state, data)
                    self.transport.send(
                        user_id,
                        "Сообщение добавлено в тестовую отправку.",
                        [[
                            button(
                                "Завершить тестовую отправку",
                                "!preview_commit",
                                "positive",
                            ),
                            button(
                                "Отмена",
                                "!preview_assignment {}".format(data["assignment_id"]),
                                "negative",
                            ),
                        ]],
                    )
                return True
        return False

    def _group_controls(self, service, user_id, group_code, notice=None):
        group = service.group(group_code)
        if group is None:
            raise ValueError("Group not found.")
        subjects_text = ", ".join(subject.name for subject in service.subjects_for_group(group_code)) or "нет"
        text = "Группа: {}\nПредметы: {}".format(group_code, subjects_text)
        if notice:
            text = "{}\n\n{}".format(notice, text)
        self.transport.send(
            user_id,
            text,
            [
                [button("+ Задание", "!sign_task {}".format(group_code), "primary"),
                 button("- Задание", "!unsign_task {}".format(group_code), "negative")],
                [button("+ Предмет", "!sign_subject {}".format(group_code), "primary"),
                 button("- Предмет", "!unsign_subject {}".format(group_code), "negative")],
                [button("Удалить группу", "!delete_group {}".format(group_code), "negative")],
                [button("Назад", "!control_group", "negative")],
            ],
        )

    def _manage_group_subjects(
        self, service, user_id, command, params, page, notice=None
    ):
        group_code = params[0]
        group = service.group(group_code)
        if group is None:
            raise ValueError("Group not found.")
        assigned = command == "!unsign_subject"
        if len(params) == 2:
            subject_id = int(params[1])
            if assigned:
                service.remove_subject_from_group(group_code, subject_id)
                message = "Предмет удалён из группы."
            else:
                service.add_subject_to_group(group_code, subject_id)
                message = "Предмет добавлен в группу."
            self._group_controls(service, user_id, group_code, message)
            return
        current_ids = {subject.id for subject in service.subjects_for_group(group_code)}
        subjects = [subject for subject in service.subjects() if (subject.id in current_ids) == assigned]
        if not subjects:
            if assigned:
                self.transport.send(
                    user_id,
                    "В этой группе нет предметов для удаления.",
                    [[button("Отмена", "!control_group {}".format(group_code), "negative")]],
                )
                return
            text = "Нет предметов, которые можно назначить этой группе."
            if notice:
                text = "{}\n\n{}".format(notice, text)
            self.transport.send(
                user_id,
                "{}\nСоздайте предмет или вернитесь к группе.".format(text),
                [
                    [
                        button(
                            "Добавить предмет",
                            "!create_subject_group {}".format(group_code),
                            "primary",
                        )
                    ],
                    [
                        button(
                            "Отмена",
                            "!control_group {}".format(group_code),
                            "negative",
                        )
                    ],
                ],
            )
            return
        items = [
            {"id": subject.id, "name": subject.name, "color": "positive"}
            for subject in subjects
        ]
        prefix = "{} {}".format(command, group_code)
        keyboard = [
            [
                button(
                    "Добавить предмет",
                    "!create_subject_group {}".format(group_code),
                    "primary",
                )
            ]
        ]
        keyboard.extend(
            list_keyboard(
                items,
                prefix,
                page,
                page_action=prefix,
                numbered=True,
                color_key="color",
            )
        )
        text = "Нажмите номер предмета, чтобы назначить его группе {}:\n{}".format(
            group_code, numbered_list_text(items, page)
        )
        if notice:
            text = "{}\n\n{}".format(notice, text)
        self.transport.send(
            user_id,
            text,
            keyboard
            + [[button("Отмена", "!control_group {}".format(group_code), "negative")]],
        )

    def _manage_group_tasks(self, service, user, command, params, page):
        group_code = params[0]
        if service.group(group_code) is None:
            raise ValueError("Group not found.")
        remove = command == "!unsign_task"
        if len(params) == 2:
            task_id = int(params[1])
            if remove:
                service.remove_assignment(group_code, task_id)
                self._group_controls(
                    service,
                    user.platform_user_id,
                    group_code,
                    "Задание снято с группы.",
                )
            else:
                service.set_state(user, "set_due_date", {"group_code": group_code, "task_id": task_id})
                self.transport.send(
                    user.platform_user_id,
                    "Введите срок сдачи (дд.мм.гггг чч:мм) или назначьте задание без срока.",
                    [[
                        button("Без срока", "!skip_due_date"),
                        button(
                            "Отмена",
                            "!control_group {}".format(group_code),
                            "negative",
                        ),
                    ]],
                )
            return
        if remove:
            assignments = service.assignments_for_group(group_code)
            if not assignments:
                self._send_empty_list(
                    user.platform_user_id,
                    "В этой группе пока нет заданий для снятия.",
                )
                return
            items = [
                {"id": assignment.task.id, "name": assignment.task.name}
                for assignment in assignments
            ]
        else:
            tasks = service.tasks_available_to_group(group_code)
            if not tasks:
                self._send_empty_list(
                    user.platform_user_id,
                    "Для этой группы пока нет доступных заданий.",
                )
                return
            items = [{"id": task.id, "name": task.name} for task in tasks]
        self.transport.send(
            user.platform_user_id,
            "Выберите задание для группы {}:\n{}".format(
                group_code, numbered_list_text(items, page)
            ),
            list_keyboard(
                items,
                "{} {}".format(command, group_code),
                page,
                page_action="{} {}".format(command, group_code),
                numbered=True,
            )
            + [[button("Отмена", "!control_group {}".format(group_code), "negative")]],
        )

    def _show_review(self, service, admin_id, student_id, assignment_id):
        assignment = service.assignment(assignment_id)
        user = service.user(student_id, self.platform)
        if user is None or user.group_code != assignment.group_code:
            raise ValueError("Student or assignment not found.")
        submission = service.submission(user, assignment_id)
        if submission is None:
            self.transport.send(
                admin_id,
                "Задание: {}\nСтудент {} {}\nРешение ещё не отправлено.".format(
                    assignment.task.name, user.platform, student_id
                ),
                forward_ids=json.loads(assignment.task.material_ids or "[]") or None,
            )
            return
        text = "Задание: {}\nСтудент {} {}\nСтатус: {}".format(
            assignment.task.name, user.platform, user.platform_user_id, STATUS_TEXT[submission.status]
        )
        files = json.loads(submission.file_ids or "[]")
        self.transport.send(
            admin_id,
            text,
            [[button("Принять", "!accept {} {}".format(student_id, assignment_id), "positive"),
              button("Отклонить", "!decline {} {}".format(student_id, assignment_id), "negative")]],
            forward_ids=files or None,
        )

    def _request_text(self, message):
        payload = message.get("payload")
        if payload is not None:
            if isinstance(payload, dict):
                payload = payload.get("command", "")
            if isinstance(payload, str):
                try:
                    decoded = json.loads(payload)
                    if isinstance(decoded, str):
                        payload = decoded
                except ValueError:
                    pass
                return str(payload)
        return str(message.get("text", "") or "")

    @staticmethod
    def _parse_command(text):
        text = text.strip()
        if not text.startswith("!"):
            return None, [], 0
        page = 0
        match = re.search(r"-goto_(\d+)$", text)
        if match:
            page = int(match.group(1))
            text = text[: match.start()]
        try:
            parts = shlex.split(text)
        except ValueError:
            return None, [], page
        if not parts:
            return None, [], page
        return parts[0].lower(), parts[1:], page

    @staticmethod
    def _parse_due_date(value):
        for date_format in ("%d.%m.%Y %H:%M", "%d/%m/%Y %H:%M"):
            try:
                return datetime.strptime(value, date_format)
            except ValueError:
                continue
        return None

    @staticmethod
    def _due_text(due_at):
        return due_at.strftime("%d.%m.%Y %H:%M") if due_at else "без срока"

    def _menu(self, user_id, text):
        self.transport.send(user_id, text, [[button("Выбрать предмет", "!subjects")]])

    def _admin_menu(self, service, user_id, text):
        review_color = (
            "positive"
            if service.has_submissions_to_review()
            else "primary"
        )
        self.transport.send(
            user_id,
            text,
            [
                [button("Проверить задание", "!subjects", review_color)],
                [button("Добавить задание", "!create_task", "primary")],
                [
                    button("Группы", "!control_group", "secondary"),
                    button("Предметы", "!control_subject", "secondary"),
                    button("Задания", "!control_tasks", "secondary"),
                ],
            ],
        )

    def _send_empty_list(self, user_id, text):
        self.transport.send(
            user_id,
            text,
            [[button("Отмена", "!menu", "negative")]],
        )


class _EmptySubmission:
    status = 0
