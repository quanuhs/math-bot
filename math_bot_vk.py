import sqlite3 as sql
import time
import vk_api
from vk_api.bot_longpoll import VkBotLongPoll, VkBotEventType
from datetime import datetime

import psycopg2
import os

import json


# База данных
try:
    #connection = psycopg2.connect(DATABASE_URL, sslmode='require')
    connection = sql.connect("math.sqlite3", check_same_thread=False)
    q = connection.cursor()

    q.execute('''CREATE TABLE user_info
        (
        User_ID INTEGER,
        Group_ID TEXT,
        Status TEXT,
        Additional_Status TEXT
        )
        ''')

    q.execute('''CREATE TABLE user_tasks
        (
        User_ID INTEGER,
        Task_ID INTEGER,
        End_Time INTEGER,
        Status INTEGER,
        Files TEXT
        )
        ''')

    q.execute('''CREATE TABLE group_info
        (
        Group_ID TEXT,
        Group_Password TEXT,
        Tasks TEXT
        )
        ''')

    q.execute('''CREATE TABLE group_subjects
                (
                Group_ID TEXT,
                Subject_ID INTEGER
                )
                ''')

    # Поменять на: Task_ID MEDIUMINT NOT NULL AUTO_INCREMENT
    q.execute('''CREATE TABLE tasks
        (
        Subject_ID INTEGER,
        Task_ID INTEGER PRIMARY KEY AUTOINCREMENT,
        Task_Name TEXT,
        Task_Files TEXT
        )
        ''')

    q.execute('''CREATE TABLE subject
            (
            Subject_ID INTEGER PRIMARY KEY AUTOINCREMENT,
            Subject_Name TEXT
            )
            ''')
    connection.commit()
    connection.close()

except Exception as E:
    print("База уже создана.")


# Данные
#Заполнить

# keyboards
def create_keyboard(inline, buttons):
    keyboard = {
        "inline": inline,
        "one_time": inline,
        "buttons": buttons

    }

    keyboard = json.dumps(keyboard, ensure_ascii=False).encode('utf-8')
    keyboard = str(keyboard.decode('utf-8'))
    return keyboard


def keyboard_one(inline, text1, color1, payload1):
    keyboard = {
        "inline": inline,
        "buttons": [
            [get_button(text1, color1, payload1)]
                    ]
    }

    keyboard = json.dumps(keyboard, ensure_ascii=False).encode('utf-8')
    keyboard = str(keyboard.decode('utf-8'))
    return keyboard


def keyboard_two(inline, text1, color1, payload1, text2, color2, payload2):
    keyboard = {
        "inline": inline,
        "buttons": [
            [get_button(text1, color1, payload1)],
            [get_button(text2, color2, payload2)]
                    ]
    }

    keyboard = json.dumps(keyboard, ensure_ascii=False).encode('utf-8')
    keyboard = str(keyboard.decode('utf-8'))
    return keyboard


def get_button(label, color, payload):
    return {
        "action": {
            "type": "text",
            "payload": json.dumps(payload),
            "label": label
        },
        "color": color
    }

def menu(user_id, text):
    keyboard = {
        "one_time": False,
        "buttons": [
            [get_button("Выбрать предмет", "primary", "!subject")]
        ]

    }

    keyboard = json.dumps(keyboard, ensure_ascii=False).encode('utf-8')
    keyboard = str(keyboard.decode('utf-8'))

    msg_k(user_id, keyboard, text)


def list_keyboard(inline, array, page_forward, index, req, colms, print_index):
    buttons_array = []
    mass = []

    if len(array) > 10:
        if colms:
            offset = 8
        else:
            offset = 5
    else:
        if colms:
            offset = 10
        else:
            offset = 5

    page_forward = (offset * page_forward)

    if not inline:
        color = "primary"
    else:
        color = "secondary"

    for i in range(page_forward, len(array)):
        if print_index != -1:
            print(array[i])
            additional_text = array[i][print_index]

        else:
            additional_text = i + 1

        buttons_array.append(get_button(str(array[i][index]), color, str(req) + " " + str(additional_text)))

        if len(buttons_array) > 0:
            if colms:
                if i%2 == 1:
                    mass.append(buttons_array)
                    buttons_array = []
            else:
                mass.append(buttons_array)
                buttons_array = []

        if i == page_forward + offset - 1:
            break

    b_reg = []
    if page_forward > 0:
        b_reg.append(get_button("<--", "negative", str(req) + "-goto_" + str((page_forward - offset)//offset)))

    if len(array) > (page_forward + offset):
        b_reg.append(get_button("-->", "positive", str(req) + "-goto_" + str((page_forward + offset)//offset)))
    else:
        if colms:
            if len(array)%2 == 1:
                mass.append([get_button(str(array[len(array)-1][index]), "secondary", str(req) + " "
                                        + str(array[len(array)-1][index]))])

    if len(b_reg) != 0:
        mass.append(b_reg)

    if not inline:
        mass.append([get_button("Отмена", "negative", "!menu")])

    keyboard = {
        "inline": inline,
        "buttons": mass
    }

    keyboard = json.dumps(keyboard, ensure_ascii=False).encode('utf-8')
    keyboard = str(keyboard.decode('utf-8'))
    return keyboard


# keyboards
def msg(user_id, text):
    vk.method("messages.send",
              {"user_id": user_id,
               "message": text,
               "random_id": 0})


def msg_k(user_id, keyboard, text):
    vk.method("messages.send",
              {"user_id": user_id,
               "message": text,
               "keyboard": keyboard,
               "random_id": 0})

def msg_resend(user_id, resend, the_keyboard, text):
    vk.method("messages.send",
              {"user_id": user_id,
               "message": text,
               "keyboard": the_keyboard,
               "forward_messages": resend,
               "random_id": 0})

def msg_resend_nokey(user_id, resend, text):
    vk.method("messages.send",
              {"user_id": user_id,
               "message": text,
               "forward_messages": resend,
               "random_id": 0})

def register_user():
    try:
        reg_data = request.split(" ")
        group_id = reg_data[1]
        group_password = reg_data[2]

        q.execute("SELECT * FROM group_info WHERE Group_ID = '%s' and Group_Password = '%s'"
                  % (group_id, group_password))
        group_result = q.fetchall()

        if len(group_result) > 0:
            q.execute(
                "INSERT INTO user_info (User_ID, Group_ID, Status, Additional_Status) VALUES ('%s', '%s', '%s', '%s')"
                % (user_id, group_id, "", ""))

            try:

                group = Group(group_result[0])
                group_tasks = group.get_tasks()
                value = ""
                for i in range(len(group_tasks)):
                    task_id = group_tasks[i]["id"]
                    task_endtime = group_tasks[i]["end_time"]

                    value += "('%s', '%s', '%s', '%s', '%s'),"%(user_id, task_id, task_endtime, 0, "")

                value = value[:-1]
                q.execute("INSERT INTO user_tasks (User_ID, Task_ID, End_Time, Status, Files) VALUES %s" % value)

            except Exception:
                print("Trouble!"/0)

            connection.commit()
            menu(user_id, "Добро пожаловать!")

        else:

            msg(user_id, "🚫 Неправильный ввод логина и/или пароля."
                         "\nСчитанный ввод: {логин: %s | пароль: %s}"%(group_id, group_password))

    except Exception as e:
        print("ok"/0)
        msg(user_id, "⚠ Некорректный ввод логина и/или пароля.")


def get_task_text_status(task_status):
    text_statuses = ["Не выполнено", "Отправлено (не проверенно)", "Принято без замечаний", "Принято с замечанием"]
    return text_statuses[task_status]


def get_groups_by_subject(subject_id):
    q.execute("SELECT * FROM group_subjects WHERE Subject_ID = '%s'" % subject_id)
    groups = q.fetchall()

    text_grouplist = ""
    group_names = []
    for i in range(len(groups)):
        group_id = groups[i][0]
        text_grouplist += "%s. %s\n"% (i+1, group_id)
        group_names.append({"name": group_id})

    return {"name": get_subject_name_by_id(subject_id), "amount": len(groups),
            "text": text_grouplist, "group_names": group_names}


def get_subjects():
    q.execute("SELECT * FROM subject")
    subjects = q.fetchall()
    return subjects


class Admin:
    def __init__(self, data):
        self.id = data[0]
        self.group_id = data[1]
        self.status = data[2]
        self.additional_status = data[3]

    def update_status(self, status):
        self.status = status
        q.execute("UPDATE user_info SET Status = '%s' WHERE User_ID = '%s'" % (self.status, self.id))
        connection.commit()

    def update_additional_status(self, additional_status):
        self.additional_status = additional_status
        q.execute(
            "UPDATE user_info SET Additional_Status = '%s' WHERE User_ID = '%s'" % (self.additional_status, self.id))
        connection.commit()

    def add_to_send(self, msg_id):
        print(self.status)
        if str(self.status).startswith("sending_files-"):
            to_send = str(self.additional_status).split(",")
            to_send.append(msg_id)
            self.update_additional_status(make_list_string(to_send, ","))


def get_subject_name_by_id(subject_id):
    q.execute("SELECT * FROM subject WHERE Subject_ID = '%s'"%subject_id)
    res = q.fetchone()
    return res[1]

def get_group(group_id):
    q.execute("SELECT * FROM group_info WHERE Group_ID = '%s'" % group_id)
    group_result = q.fetchall()

    group = Group(group_result[0])
    return group

class Student:
    def __init__(self, data):
        self.id = data[0]
        self.group_id = data[1]
        self.status = data[2]
        self.additional_status = data[3]

    def transfer_to_send(self):
        if str(self.status).startswith("sending_files-") and self.additional_status != "":
            task_id = str(self.status).replace("sending_files-", "")
            task = self.get_task_by_id(task_id)
            task_files = task["files"]

            if task_files == "":
                task.update({"files": self.additional_status})
            else:
                task.update({"files": task_files + ","+self.additional_status})

            task_files = task["files"]
            q.execute("UPDATE user_tasks SET Files = '%s', Status = '%s' WHERE Task_ID = '%s'" % (task_files, 1, task_id))
            connection.commit()
            self.update_additional_status("")

    def add_to_send(self, msg_id):
        print(self.status)
        if str(self.status).startswith("sending_files-"):
            to_send = str(self.additional_status).split(",")
            to_send.append(msg_id)
            self.update_additional_status(make_list_string(to_send, ","))

    def get_task_by_id(self, task_id):
        q.execute("SELECT * FROM user_tasks WHERE User_ID = '%s' AND Task_ID = '%s'" % (self.id, task_id))
        task_by_id = q.fetchone()
        if task_by_id is None:
            return False
        else:
            task = get_task(task_by_id)
            return task

    def get_subject_tasks(self, subject_id):
        q.execute("SELECT ut.* FROM user_tasks as ut JOIN tasks AS t WHERE ut.Task_ID = t.Task_ID AND t.Subject_ID = '%s' AND ut.User_ID = '%s'" % (subject_id, self.id))
        tasks_result = q.fetchall()

        tasks = []
        tasks_info = ""
        # Информация по всем заданиям.

        for i in range(len(tasks_result)):
            task = get_task(tasks_result[i])
            tasks_info += "%s. %s\nСтатус: %s\n\n" % (i + 1, task["name"], get_task_text_status(task["status"]))
            tasks.append(task)

        tasks = {"subject_id": subject_id, "tasks": tasks, "tasks_amount": len(tasks_result), "tasks_info": tasks_info}
        return tasks

    def update_status(self, status):
        self.status = status
        q.execute("UPDATE user_info SET Status = '%s' WHERE User_ID = '%s'"%(self.status, self.id))
        connection.commit()

    def update_additional_status(self, additional_status):
        self.additional_status = additional_status
        q.execute("UPDATE user_info SET Additional_Status = '%s' WHERE User_ID = '%s'"%(self.additional_status, self.id))
        connection.commit()


class Group:
    def __init__(self, data):
        self.id = data[0]
        self.password = data[1]
        self.task_ids = str(data[2]).split(",")

    def get_subjects_id(self):
        q.execute("SELECT * FROM group_subjects WHERE Group_ID = '%s'" % self.id)
        subjects = q.fetchall()
        data = []
        for subject in subjects:
            data.append(subject[1])
        return data

    def update_date(self, task_id, date):
        print("ok")

    def get_subjects(self):
        q.execute("SELECT * FROM subject WHERE Subject_ID IN (%s)"%make_list_string(self.get_subjects_id(), ","))
        subject_result = q.fetchall()
        subjects = []
        for i in range(len(subject_result)):
            subjects.append({"id": subject_result[i][0], "name": subject_result[i][1]})
        return subjects

    def get_tasks(self):
        saver = self.task_ids

        tasks_ids = []
        for task in saver:
            task_splitter = str(task).split("_")
            tasks_ids.append({"id": task_splitter[0], "end_time": task_splitter[1]})

        return tasks_ids

    def get_task_ids_by_subject(self, subject_id):
        #q.execute("SELECT * FROM tasks WHERE Subject_ID = '%s' AND Task_ID IN (SELECT DISTINCT Task_ID FROM user_tasks WHERE User_ID IN (SELECT User_ID FROM group_info WHERE Group_ID = '%s'))" % (subject_id, self.id))
        q.execute("SELECT Task_ID, Task_Name FROM tasks WHERE Subject_ID = '%s' AND Task_ID IN (SELECT DISTINCT Task_ID FROM user_tasks WHERE User_ID IN (SELECT User_ID FROM user_info WHERE Group_ID = '%s'))" % (subject_id, self.id))
        tasks = q.fetchall()
        res = []
        text = ""
        if len(tasks) == 0:
            text = "Не найдено"
        else:
            for i in range(len(tasks)):
                res.append({"id": tasks[i][0], "name": tasks[i][1]})
                text += "%s. %s (id:%s)\n\n" % ((i+1), tasks[i][1], tasks[i][0])

        return {"tasks": res, "text": text}

    def update_password(self, new_password):
        self.password = new_password
        q.execute("UPDATE group_info SET Password = '%s' WHERE Group_ID = '%s'" % (self.password, self.id))
        connection.commit()

    def update_id(self, new_id):
        old_id = self.id
        self.id = new_id
        q.execute("UPDATE group_info SET Group_ID = '%s' WHERE Group_ID = '%s'" % (self.id, old_id))
        connection.commit()

    def add_task(self, task_id, task_endtime, task_files):
        self.task_ids.append("%s_%s" % (task_id, task_endtime))
        q.execute("UPDATE group_info SET Tasks = '%s' WHERE Group_ID = '%s'" % (make_list_string(self.task_ids, ","), self.id))

        group_users = self.__get_students_ids()

        multy_insert = ""
        for group_users_id in group_users:
            multy_insert += "('%s', '%s', '%s', '%s', '%s'),"%(group_users_id, task_id, task_endtime, 0, task_files)

        multy_insert = multy_insert[:-1]

        q.execute("INSERT INTO user_tasks (User_ID, Task_ID, End_Time, Status, Files) VALUES %s" % multy_insert)
        connection.commit()

    def remove_task(self, task_id):
        for i in range(len(self.task_ids)):
            if str(self.task_ids[i]).startswith(str(task_id)+"_"):
                self.task_ids.pop(i)
                q.execute("UPDATE group_info SET Tasks = '%s' WHERE Group_ID = '%s'" % (make_list_string(self.task_ids, ","), self.id))
                break

        q.execute("DELETE FROM user_tasks WHERE Task_ID = '%s' AND User_ID IN (SELECT User_ID FROM user_info WHERE Group_ID = '%s')" % (task_id, self.id))
        connection.commit()

    def __get_students_ids(self):
        q.execute("SELECT * FROM user_info WHERE Group_ID = '%s'" % self.id)
        group_users = q.fetchall()
        students_ids = []
        for i in range(len(group_users)):
            students_ids.append(group_users[i][0])

        return students_ids

    def get_students_info(self, subject_id):
        q.execute("SELECT * FROM user_info WHERE Group_ID = '%s'" % self.id)
        group_students = q.fetchall()
        students_list = []
        text = ""

        unchecked_tasks = get_group_tasks_amount(subject_id, 1, self.id)

        if len(group_students) == 0:
            text = "Не найдено."
        else:
            for i in range(len(group_students)):
                us = vk.method("users.get", {"user_ids": group_students[i][0]})

                try:

                    task_amount = unchecked_tasks.get(group_students[i][0])
                    if task_amount is None:
                        task_amount = 0

                except KeyError:
                    task_amount = 0

                students_list.append({"name": "%s %s" % (us[0].get('first_name'), us[0].get('last_name')), "id": group_students[i][0], "unchecked_tasks": task_amount})
                text += "%s. @id%s (%s) [%s]\n" % ((i+1), group_students[i][0], "%s %s" % (us[0].get('first_name'), us[0].get('last_name')), task_amount)

        return {"students": students_list, "text": text}

    def add_subject(self, subject_id):
        subjects = self.subjects.split(",")
        subjects.append(subject_id)
        self.subjects = make_list_string(subjects, ",")
        q.execute("UPDATE group_info SET Subjects = '%s' WHERE Group_ID = '%s'" % (self.subjects, self.id))
        connection.commit()

    def remove_subject(self, subject_id):
        subjects = self.subjects.split(",")
        for i in range(len(subjects)):
            if int(subjects[i]) == int(subject_id):
                subjects.pop(i)
                self.subjects = make_list_string(subjects, ",")
                break
        q.execute("UPDATE group_info SET Subjects = '%s' WHERE Group_ID = '%s'" % (self.subjects, self.id))
        connection.commit()


def get_group_tasks_amount(subject_id, group_id, status_id):
    q.execute("SELECT User_ID, COUNT(*) as 'Amount' FROM user_tasks INNER JOIN tasks ON user_tasks.Task_ID = tasks.Task_ID WHERE Subject_ID = '%s' AND Status = '%s' AND User_ID IN (SELECT User_ID FROM user_info WHERE Group_ID = '%s') GROUP BY User_ID" % ("1", "1", "ikpi93"))

    students = q.fetchall()
    print(students)
    info = {}
    for i in range(len(students)):
        info.update({students[i][0]: students[i][1]})

    print(info)
    return info


def get_task(data):
    task_id = data[1]
    q.execute("SELECT * FROM tasks WHERE Task_ID = '%s'" % task_id)
    task_result = q.fetchall()
    name = task_result[0][2]
    subject_id = task_result[0][0]
    task_files = task_result[0][3]
    end_time = data[2]
    status = data[3]
    files = data[4]

    return {"id": task_id, "name": name, "subject_id": subject_id, "task_files": task_files, "end_time": end_time, "status": status, "files": files}


def extract_list_keyboard(user, request, inline, data, index, word, goto_text, colms, print_index):
    word = str(word)
    if request.startswith(word + " "):
        number = str(request).replace(word + " ", "")
        if number.isnumeric():
            number = int(number) - 1
            if len(data) > number >= 0:
                return data[number]
            else:
                msg(user.id, "⚠ Вы ввели неверное значение.\n Число должно быть больше 0 и меньше %s.\n\nКоманда: %s число" % (len(data), word))
                return False

    elif request.startswith(word+"-goto_"):
        number = str(request).replace(word + "-goto_", "")
        if number.isnumeric():
            number = int(number)
            if len(data) > number >= 0:
                msg_k(user.id, list_keyboard(inline, data, number, index, word, colms, print_index), goto_text)
                return False


def make_list_string(input_list, symbol):
    if isinstance(input_list, list):
        output_sting = ""
        for i in range(len(input_list)):
            if input_list[i]:
                output_sting += "%s%s" % (input_list[i], symbol)

        output_sting = output_sting[:-1]
        return output_sting

    else:
        return str(input_list)

def get_student_by_id(user_id):
    q.execute("SELECT * FROM user_info WHERE User_ID = '%s'" % (user_id))
    student_data = q.fetchall()
    if len(student_data) > 0:
        the_student = Student(student_data[0])
        return the_student
    else:
        return False

def get_time(time):
    return "20/20/2020"

def delete_user(user_id):
    q.execute("DELETE FROM user_info WHERE User_ID = '%s'"% user_id)
    q.execute("DELETE FROM user_tasks WHERE User_ID = '%s'"% user_id)
    connection.commit()

def request_handler(request):
    orginal_request = request
    request = request.lower()

    if request == "!menu":
        if student.status != "":
            student.update_status("")

        if student.additional_status != "":
            student.update_additional_status("")

        menu(student.id, "Возвращаем вас в меню.")
        return


    # Статус + request
    if str(student.status).startswith("subject_selected-"):
        if request.startswith("!task") or request.startswith("!see") or request.split("!send"):
            tasks = student.get_subject_tasks(str(student.status).replace("subject_selected-", ""))
            if request.startswith("!task ") and not request.__contains__("goto") and request.count(" ") == 1:
                request = request.replace("!task ", "!task %s " % tasks["subject_id"])

            if request.startswith("!task %s" % tasks["subject_id"]):
                task_choice = extract_list_keyboard(student, request, True, tasks["tasks"], "name",
                                                    "!task %s" % tasks["subject_id"],
                                                    "Список заданий: \n\n%s" % tasks["tasks_info"], False, -1)
                if task_choice:
                    task_description = "id: %s\nНазвание: %s.\nСтатус: %s.\nСрок выполнения: %s\n" % (
                    task_choice["id"], task_choice["name"], get_task_text_status(task_choice["status"]),
                    get_time(task_choice["end_time"]))
                    if task_choice["files"] == "":
                        attached_keyboard = keyboard_one(True, "Отправить решение", "positive", "!send %s %s" % (tasks["subject_id"], task_choice["id"]))
                    else:
                        attached_keyboard = keyboard_two(True, "Дополнить решение", "positive", "!send %s %s" % (tasks["subject_id"], task_choice["id"]),
                                                       "Посмотреть отправленное", "primary", "!see %s %s" % (tasks["subject_id"], task_choice["id"]))

                    msg_resend(student.id, task_choice["task_files"], attached_keyboard, task_description)

            elif request.startswith("!see "):
                if not request.__contains__("goto") and request.count(" ") == 1:
                    request = request.replace("!see ", "!see %s " % tasks["subject_id"])

                see_task_id = request.replace("!see %s " % tasks["subject_id"], "")
                print(see_task_id)
                see_task = student.get_task_by_id(see_task_id)

                if see_task:
                    msg_resend(student.id, see_task["files"],
                               keyboard_one(True, "Дополнить решение", "positive", "!send %s" % see_task["id"]),
                               "Отправлено вами:\n\nid: %s.\nНазвание: %s.\n" % (see_task["id"], see_task["name"]))
                else:
                    msg(student.id, "Вы ещё ничего не отправляли для этого задания.")

            elif request.startswith("!send "):
                if not request.__contains__("goto") and request.count(" ") == 1:
                    request = request.replace("!send ", "!send %s " % tasks["subject_id"])

                send_task_id = request.replace("!send %s " % tasks["subject_id"], "")
                task = student.get_task_by_id(send_task_id)
                if task:
                    student.update_status("sending_files-%s" % send_task_id)
                    msg_k(student.id,
                          keyboard_two(False, "Сохранить и отправить", "primary", "!commit", "Отмена", "negative",
                                       "!menu"),
                          "Отправляйте файлы в сообщения.\nКак только вы закончите с отправкой нажмите на кнопку [Сохранить и отправить].\nИли введите команду: !commit")

                else:
                    msg(student.id, "Задание с таким id не найдено. Проверьте ввод.")

    elif str(student.status).startswith("sending_files-"):
        if request == "!commit":
            if student.additional_status != "":
                student.transfer_to_send()
                student.update_status("")
                menu(student.id, "Файлы загружены и отправлены. Вы можете изменить их, редоктировав сообщение.")

            else:
                msg(student.id, "К сожалению, нет считанных сообщений.\nПопробуйте разбить сообщение на несколько.")
        else:
            if not request.startswith("!"):
                msg_resend_nokey(student.id, event.object["id"], "Сообщение принято!")
                student.add_to_send(event.object["id"])


    # Выбор предмета
    if request.startswith("!subject"):
        if request == "!subject":
            msg_k(student.id, list_keyboard(False, get_group(student.group_id).get_subjects(), 0, "name", "!subject", False, -1), "Список предметов:")
        else:
            #сюда
            subject_choice = extract_list_keyboard(student, request, False, get_group(student.group_id).get_subjects(), "name", "!subject", "Список предметов:", False, "id")
            if subject_choice:
                tasks = student.get_subject_tasks(subject_choice["id"])
                student.update_status("subject_selected-%s" % subject_choice["id"])
                msg_k(student.id, list_keyboard(True, tasks["tasks"], 0, "name", "!task %s" % subject_choice["id"], False, "id"), "Список заданий: \n\n%s"%tasks["tasks_info"])

    elif request == "!delete":
        msg(student.id, "Deleted!")
        delete_user(student.id)

def admin_create_keyboard():
    buttons = [[get_button("Создать задание", "primary", "!create_task"), get_button("Создать группу", "primary", "!create_group")],
               [get_button("Создать предмет", "secondary", "!create_subject")], [get_button("Отменить", "negative", "!menu")]]
    return create_keyboard(False, buttons)

def admin_menu_keyboard():
    buttons = [[get_button("Проверить задания", "positive", "!subjects")],
               [get_button("Управление", "primary", "!control"), get_button("Создать", "secondary", "!create")]]

    return create_keyboard(False, buttons)

def get_unchecked_tasks(group_id):
    return group_id

def admin_request_handler(request):
    if request == "!menu":
        if admin.status != "":
            admin.update_status("")

        if admin.additional_status != "":
            admin.update_additional_status("")

        msg_k(admin.id, admin_menu_keyboard(), "Панель администратора.")
        return

    if request == "!delete":
        msg(admin.id, "Deleted!")
        delete_user(admin.id)

    if admin.status == "subject":
        selected_subject = get_groups_by_subject(admin.additional_status)
        group_choice = extract_list_keyboard(admin, request, True, selected_subject["group_names"], "name", "!group %s" % admin.additional_status, "Список групп по предмету %s:\n\n%s" % (selected_subject["name"], selected_subject["text"]), True, "id")
        if group_choice:
            group = get_group(group_choice["name"])
            students = group.get_students_info(admin.additional_status)
            msg_k(admin.id, list_keyboard(True, students["students"], 0, "name", "!group %s" % group.id, False, 0), "Студенты группы %s:\n%s\n"% (group.id, students["text"]))

    if request.startswith("!subjects"):
        if request == "!subjects":
            msg_k(admin.id, list_keyboard(False, get_subjects(), 0, 1, "!subjects", False, 0), "Список предметов:")
        else:
            subject_choice = extract_list_keyboard(admin, request, False, get_subjects(), 1, "!subjects",
                                                   "Список предметов:", False, 0)

            if subject_choice:
                admin.update_status("subject")
                selected_subject = get_groups_by_subject(subject_choice[0])
                admin.update_additional_status(str(subject_choice[0]))
                msg_k(admin.id, list_keyboard(True, selected_subject["group_names"], 0, "name", "!group %s" % subject_choice[0], True),
                      "Список групп по предмету %s:\n\n%s" % (selected_subject["name"], selected_subject["text"]))


    if admin.status == "":
        if request == "!create":
            msg_k(admin.id, admin_create_keyboard(), "Вы можете создать:\n1. Задание (!create_task)\n2. Группу (!create_group)\n3. Предмет (!create_subject)")

        elif request == "!check":
            print("ok")

        elif request == "!create_task":
            admin.update_status("create_task")
            msg_k(admin.id, keyboard_two(False, "Сохранить", "positive", "!accept", "Отменить", "negative", "!menu"), "Отправляйте сообщения с заданием.\nКогда вы закончите, нажмите на кнопку: [Сохранить]\nИли: !accept")

        elif request == "!create_group":
            admin.update_status("create_group")

        elif request == "!create_subject":
            admin.update_status("create_subject")


# Main:
for event in longpoll.listen():
    try:
        if event.type == VkBotEventType.MESSAGE_NEW:
            user_id = event.object.from_id    # Id пользователя ВК.
            request = str(event.object.text)  # Обробатываем сообщение от пользователя.
            payload = event.object.get("payload")  # Получаем payload (в случае, если используется клавиатура)

            if payload is not None:
                request = payload.replace("\"", "")

            # Ищем пользователя в базе данных:

            connection = sql.connect("math.sqlite3", check_same_thread=False)
            q = connection.cursor()
            q.execute("SELECT * FROM user_info WHERE User_ID = '%s'" % (user_id))
            user_data = q.fetchall()
            if not len(user_data) > 0:
                # Если пользователь не зарегестирован, то проверяем его сообщение на корректный ввод рег. данных:
                if request.startswith("!register ") and request.__contains__(" "):
                    is_admin = False
                    for i in range(len(admins_id)):
                        if user_id == admins_id[i]:
                            q.execute(
                                "INSERT INTO user_info (User_ID, Group_ID, Status, Additional_Status) VALUES ('%s', '%s', '%s', '%s')" % (
                                user_id, "admin", "", ""))
                            connection.commit()
                            is_admin = True
                            msg_k(user_id, admin_menu_keyboard(), "Панель администратора")

                    if not is_admin:
                        register_user()

            else:
                print(user_data, ">>:", request)
                # Производим все необходимые дела?

                if user_data[0][1] != "admin":
                    student = Student(user_data[0])
                    request_handler(request)
                else:
                    admin = Admin(user_data[0])
                    admin_request_handler(request)

                connection.close()  # Закрываем соединение.


    except Exception as E:
        time.sleep(1)
        print("Error "/0, E)