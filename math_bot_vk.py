import sqlite3 as sql
import time
import vk_api
from vk_api.bot_longpoll import VkBotLongPoll, VkBotEventType
from datetime import datetime
import pymysql


import os

import json

# Ключи авторизации.
token = os.environ.get('key')
vk_group_id = os.environ.get('group_id')

DB = os.environ.get('CLEARDB_DATABASE_URL')




DB = DB.replace("mysql://", "").split(":")

DB_Username = DB[0]
DB_Password = DB[1].split("@")
DB_Host = DB_Password[1].replace("?reconnect=true", "").split("/")
DB_Name = DB_Host[1]
DB_Host = DB_Host[0]
DB_Password = DB_Password[0]


# База данных
try:
    connection = pymysql.connect(host=DB_Host, user=DB_Username, password=DB_Password, db = DB_Name)
    #connection = pymysql.connect(host=DB_Host, user=DB_Username, password=DB_Password, db=DB_Database)
    #connection = psycopg2.connect(DATABASE_URL, sslmode='require')
    #connection = sql.connect("math.sqlite3", check_same_thread=False)
    q = connection.cursor()

    q.execute('''CREATE TABLE user_info
            (
            User_ID INTEGER,
            Group_ID TEXT,
            Status TEXT,
            Additional_Status TEXT,
            Waiting_Input VARCHAR(1)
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
        Task_ID MEDIUMINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
        Task_Name TEXT,
        Task_Files TEXT
        )
        ''')

    q.execute('''CREATE TABLE subject
            (
            Subject_ID MEDIUMINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
            Subject_Name TEXT
            )
            ''')
    connection.commit()
    connection.close()

except Exception as E:
    print("База уже создана.")


# Данные

vk = vk_api.VkApi(token=token)
vk._auth_token()
vk.get_api()
longpoll = VkBotLongPoll(vk, vk_group_id)
admins_id = [1371554711, 570073]

# keyboards
def create_keyboard(inline, buttons):
    if inline:
        keyboard = {
            "inline": inline,
            "buttons": buttons

        }
    else:
        keyboard = {
            "inline": inline,
            "one_time": inline,
            "buttons": buttons

        }

    keyboard = json.dumps(keyboard, ensure_ascii=False).encode('utf-8')
    keyboard = str(keyboard.decode('utf-8'))
    return keyboard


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
            additional_text = array[i][print_index]

        else:
            additional_text = i + 1

        buttons_array.append(get_button(str(array[i][index]), color, str(req) + " " + str(additional_text)))

        if len(buttons_array) > 0:
            if colms:
                if i % 2 == 1:
                    mass.append(buttons_array)
                    buttons_array = []
            else:
                mass.append(buttons_array)
                buttons_array = []

        if i == page_forward + offset - 1:
            break

    b_reg = []
    if page_forward > 0:
        b_reg.append(get_button("<--", "negative", str(req) + "-goto_" + str((page_forward - offset) // offset)))

    if len(array) > (page_forward + offset):
        b_reg.append(get_button("-->", "positive", str(req) + "-goto_" + str((page_forward + offset) // offset)))
    else:
        if colms:
            if len(array) % 2 == 1:
                mass.append([get_button(str(array[len(array) - 1][index]), "secondary", str(req) + " "
                                        + str(array[len(array) - 1][index]))])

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

def keyboard_two_onetime(inline, text1, color1, payload1, text2, color2, payload2):
    keyboard = {
        "inline": inline,
        "one_time": True,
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
            [get_button("Выбрать предмет", "primary", "!subjects")]
        ]

    }

    keyboard = json.dumps(keyboard, ensure_ascii=False).encode('utf-8')
    keyboard = str(keyboard.decode('utf-8'))

    msg_k(user_id, keyboard, text)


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
                "INSERT INTO user_info (User_ID, Group_ID, Status, Additional_Status, Waiting_Input) VALUES ('%s', '%s', '%s', '%s', 0)"
                % (user_id, group_id, "", ""))

            try:

                group = Group(group_result[0])
                group_tasks = group.get_tasks().get("info")
                value = ""
                print(group_tasks)
                for i in range(len(group_tasks)):
                    task_id = group_tasks[i]["id"]
                    task_endtime = group_tasks[i]["end_time"]

                    value += "('%s', '%s', '%s', '%s', '%s')," % (user_id, task_id, task_endtime, 0, "")

                value = value[:-1]
                q.execute("INSERT INTO user_tasks (User_ID, Task_ID, End_Time, Status, Files) VALUES %s" % value)

            except Exception:
                msg(user_id, "Произошла ошибка в регистрации пользователя.\nСообщите администратору!")

            connection.commit()
            menu(user_id, "Добро пожаловать!")

        else:

            msg(user_id, "🚫 Неправильный ввод логина и/или пароля."
                         "\nСчитанный ввод: {логин: %s | пароль: %s}"%(group_id, group_password))

    except Exception as e:
        print(str(e))
        msg(user_id, "⚠ Некорректный ввод логина и/или пароля.")


def get_task_text_status(task_status):
    text_statuses = ["📝 не выполнено.", "📨 отправлено.", "✅ принято без замечаний.", "😓 принято с замечанием."]
    return text_statuses[task_status]


def get_groups():
    q.execute("SELECT * FROM group_info")
    result = q.fetchall()
    return result


def get_groups_by_subject(subject_id):
    q.execute("SELECT * FROM group_subjects WHERE Subject_ID = '%s'" % subject_id)
    groups = q.fetchall()

    text_grouplist = ""
    group_names = []
    for i in range(len(groups)):
        group_id = groups[i][0]

        text_grouplist += "%s. %s [%s]\n"% (i+1, group_id, len(get_group_tasks_amount(subject_id, group_id, 1)))
        group_names.append({"name": group_id})

    return {"name": get_subject_name_by_id(subject_id), "amount": len(groups),
            "text": text_grouplist, "group_names": group_names}


def get_subjects():
    try:
        q.execute("SELECT * FROM subject")
        subject_result = q.fetchall()
        text = ""
        subjects = []
        for i in range(len(subject_result)):
            text += "id: %s. %s.\n" % (subject_result[i][0], subject_result[i][1])
            subjects.append({"id": subject_result[i][0], "name": subject_result[i][1]})

        return {"result": subjects, "text": text}
    except Exception:
        return {"result": [], "text": "не найдено"}


class Admin:
    def __init__(self, data):
        self.id = data[0]
        self.group_id = data[1]
        self.status = data[2]
        self.additional_status = data[3]
        self.waiting_input = data[4]


    def clear(self):
        q.execute("UPDATE user_info SET Waiting_Input = 0, Status = '', Additional_Status = ''")
        connection.commit()

    def wait_input(self, value):

        if value:
            value = 1
        else:
            value = 0

        self.waiting_input = value
        q.execute("UPDATE user_info SET Waiting_Input = '%s' WHERE User_ID = '%s'" % (value, self.id))
        connection.commit()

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
        to_send = str(self.additional_status).split(",")
        to_send.append(msg_id)
        self.update_additional_status(make_list_string(to_send, ","))

    def create_task(self, task_name, subject_id):
        q.execute("INSERT INTO tasks (Subject_ID, Task_Name, Task_Files) VALUES ('%s', '%s', '%s')" % (subject_id, task_name, self.additional_status))
        self.wait_input(False)
        self.update_additional_status("")
        self.update_status("")
        connection.commit()


def admin_control_task(task_id):
    q.execute("SELECT * FROM tasks WHERE Task_ID = '%s'" % task_id)
    task_by_id = q.fetchone()
    if task_by_id is None:
        return False
    else:
        return {"subject:": task_by_id[0], "id": task_by_id[1], "name": task_by_id[2], "files": task_by_id[3]}

def get_subject_name_by_id(subject_id):
    q.execute("SELECT * FROM subject WHERE Subject_ID = '%s'"%subject_id)
    res = q.fetchone()
    if len(res) == 0:
        return False
    else:
        return res[1]

def get_group(group_id):
    q.execute("SELECT * FROM group_info WHERE Group_ID = '%s'" % group_id)
    group_result = q.fetchall()

    if len(group_result) != 0:
        group = Group(group_result[0])
        return group
    else:
        return False

class Student:
    def __init__(self, data):
        self.id = data[0]
        self.group_id = data[1]
        self.status = data[2]
        self.additional_status = data[3]
        self.waiting_input = int(data[4])

    def wait_input(self, value):
        self.waiting_input = value
        q.execute("UPDATE user_info SET Waiting_Input = '%s'" % value)
        connection.commit()

    def get_name(self, name_case):
        us = vk.method("users.get", {"user_ids": self.id, "name_case": name_case})
        return "@id%s (%s %s)"% (self.id, us[0].get('first_name'), us[0].get('last_name'))

    def transfer_to_send(self, task_id):
            task = self.get_task_by_id(task_id)
            task_files = task["files"]

            if task_files == "":
                task.update({"files": self.additional_status})
            else:
                task.update({"files": task_files + ","+self.additional_status})

            task_files = task["files"]
            q.execute("UPDATE user_tasks SET Files = '%s', Status = '%s' WHERE Task_ID = '%s' AND User_ID = '%s'" % (task_files, 1, task_id, self.id))
            connection.commit()
            self.update_additional_status("")

    def add_to_send(self, msg_id):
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
            tasks_info += "%s. %s\nСтатус: %s\n%s\n\n" % (i + 1, task["name"], get_task_text_status(task["status"]), get_time(task["end_time"]))
            tasks.append(task)

        return {"subject_id": subject_id, "tasks": tasks, "tasks_amount": len(tasks_result), "text": tasks_info}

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
        liste = make_list_string(self.get_subjects_id(), ",")

        if liste != "":
            q.execute("SELECT * FROM subject WHERE Subject_ID IN (%s)"%liste)
            subject_result = q.fetchall()
        else:
            subject_result = []

        subjects = []
        text = ""
        for i in range(len(subject_result)):
            text += "🔷 %s (%s)\n" % (subject_result[i][1], subject_result[i][0])
            subjects.append({"id": subject_result[i][0], "name": subject_result[i][1]})

        return {"result": subjects, "text": text}

    def get_unhaved_subjects(self):
        q.execute("SELECT * FROM subject WHERE Subject_ID NOT IN (SELECT Subject_ID FROM group_subjects WHERE Group_ID = '%s')"%self.id)
        text = ""
        result = q.fetchall()
        for subj in result:
            text += "🔶️ %s (%s)\n" % (subj[1], subj[0])

        return {"result": result, "text": text}

    def get_tasks(self):
        saver = self.task_ids

        if len(saver) != 0:
            tasks_ids = []
            text_form = ""
            for task in saver:
                task_splitter = str(task).split("_")
                task = get_task_by_id(task_splitter[0])

                text_form += "➡️ %s (%s)\nНазвание: %s.\nСрок: %s.\n\n" % (get_subject_name_by_id(task.get("subject_id")), task_splitter[0], task.get("name"), get_time(float(task_splitter[1])))
                tasks_ids.append({"id": task_splitter[0], "name": task.get("name"), "end_time": task_splitter[1]})

            return {"info": tasks_ids, "text": text_form}
        else:
            return {"text": "Нет назначеных заданий."}

    def get_task_ids_by_subject(self, subject_id):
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
        q.execute("UPDATE group_info SET Group_Password = '%s' WHERE Group_ID = '%s'" % (self.password, self.id))
        connection.commit()

    def update_id(self, new_id):
        old_id = self.id
        self.id = new_id
        q.execute("UPDATE group_info SET Group_ID = '%s' WHERE Group_ID = '%s'" % (self.id, old_id))
        connection.commit()

    def add_task(self, task_id, task_endtime, task_files):
        self.task_ids.append("%s_%s" % (task_id, task_endtime))
        print(self.task_ids)
        q.execute("UPDATE group_info SET Tasks = '%s' WHERE Group_ID = '%s'" % (make_list_string(self.task_ids, ","), self.id))

        group_users = self.__get_students_ids()

        if len(group_users) == 0:
            connection.commit()
            return

        multy_insert = ""
        for group_users_id in group_users:
            multy_insert += "('%s', '%s', '%s', '%s', '%s'),"%(group_users_id, task_id, task_endtime, 0, task_files)

        multy_insert = multy_insert[:-1]

        q.execute("INSERT INTO user_tasks (User_ID, Task_ID, End_Time, Status, Files) VALUES %s" % multy_insert)
        connection.commit()

    def get_unhave_tasks(self):
        if len(self.get_subjects_id()) == 0:
            return {"result":[], "text": "Нет назначенных предметов."}

        print(self._list_tasks())
        if self._list_tasks() == "":
            q.execute("SELECT * FROM tasks WHERE Subject_ID IN (Select Subject_ID FROM group_subjects WHERE Group_ID = '%s')" % self.id)
        else:
            q.execute("SELECT * FROM tasks WHERE Task_ID NOT IN (%s) AND Subject_ID IN(SELECT Subject_ID FROM group_subjects WHERE Group_ID = '%s')" % (self._list_tasks(), self.id))

        res = q.fetchall()

        text = ""
        for line in res:
            text += "➡️ %s (%s) [%s]\nНазвание: %s.\n\n" % (get_subject_name_by_id(line[0]), line[0], line[1], line[2])
        return {"result":res, "text": text}

    def _list_tasks(self):
        task_ids = ""
        for task in self.task_ids:
            task_ids += "%s," % task.split("_")[0]
        if task_ids != "":
            task_ids = task_ids[:-1]

        return task_ids

    def get_have_tasks(self):
        q.execute("SELECT * FROM tasks WHERE Task_ID IN (%s)" % self._list_tasks())
        res = q.fetchall()

        text = ""
        for line in res:
            text += "➡️ %s (%s)\n[%s] Название: %s.\n\n" % (get_subject_name_by_id(line[0]), line[0], line[1], line[2])
        return {"result": res, "text": text}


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

        unchecked_tasks = get_group_tasks_amount(subject_id, self.id, 1)

        if len(group_students) == 0:
            text = "Не найдено."
        else:

            ids = ""
            for user in group_students:
                ids += "%s," % user[0]
            us = vk.method("users.get", {"user_ids": ids})

            for i in range(len(group_students)):
                try:
                    task_amount = unchecked_tasks.get(group_students[i][0])
                    if task_amount is None:
                        task_amount = 0

                except KeyError:
                    task_amount = 0

                if len(us) <= i:
                    us.append({"first_name": "Copy", "last_name": " of Copy"})

                students_list.append({"name": "%s %s" % (us[i].get('first_name'), us[i].get('last_name')), "id": group_students[i][0], "unchecked_tasks": task_amount})
                text += "%s. @id%s (%s) [%s]\n" % ((i+1), group_students[i][0], "%s %s" % (us[i].get('first_name'), us[i].get('last_name')), task_amount)

        return {"students": students_list, "text": text}

    def add_subject(self, subject_id):
        q.execute("INSERT INTO group_subjects (Group_ID, Subject_ID) VALUES ('%s', '%s')" % (self.id, subject_id))
        connection.commit()

    def remove_subject(self, subject_id):
        q.execute("DELETE FROM group_subjects WHERE Group_ID = '%s' AND Subject_ID = '%s'" % (self.id, subject_id))
        connection.commit()


def get_group_tasks_amount(subject_id, group_id, status_id):
    q.execute("SELECT User_ID, COUNT(*) as 'Amount' FROM user_tasks INNER JOIN tasks ON user_tasks.Task_ID = tasks.Task_ID WHERE Subject_ID = '%s' AND Status = '%s' AND User_ID IN (SELECT User_ID FROM user_info WHERE Group_ID = '%s') GROUP BY User_ID" % (subject_id, status_id, group_id))

    students = q.fetchall()
    info = {}
    for i in range(len(students)):
        info.update({students[i][0]: students[i][1]})

    return info


def get_task_by_id(task_id):
    q.execute("SELECT * FROM tasks WHERE Task_ID = '%s'" % task_id)
    res = q.fetchone()
    if len(res) == 0:
        return False
    else:
        return {"subject_id": res[0], "id": res[1], "name": res[2], "files": res[3]}

def control_keyboard():
    buttons = [
        [get_button("Группы", "primary", "!control_group")],
        [get_button("Предметы и задания", "secondary", "!esubject")],
        [get_button("Назад -->", "negative", "!menu")]

    ]

    return create_keyboard(False, buttons)

def get_vk_name(person_id, name_case):
    us = vk.method("users.get", {"user_ids": person_id, "name_case": name_case})
    return "@id%s (%s %s)"% (person_id, us[0].get('first_name'), us[0].get('last_name'))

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

def get_time(extracted_time):
    if extracted_time < time.time():
        symbol = "📕"
    else:
        if 24 * 60 * 60 > extracted_time - time.time() > 0:
            symbol = "📙"
        else:
            symbol = "📗"

    text_time = datetime.fromtimestamp(extracted_time)

    return "%s %s" % (symbol, text_time)

def delete_user(user_id):
    q.execute("DELETE FROM user_info WHERE User_ID = '%s'"% user_id)
    q.execute("DELETE FROM user_tasks WHERE User_ID = '%s'"% user_id)
    connection.commit()

def get_command(text):
    text = str(text)

    if text.startswith("!"):
        try:
            has_goto = text.__contains__("-goto_")
            if has_goto:
                # Проверяем, есть ли в сообщении команда перехода: goto.
                # Если есть, то проверяем, что команда пришла к нам с Payload и содержит number.
                number = text.split("-goto_")[1]
                if number.isnumeric():
                    number = int(number)
                else:
                    return False
                text = text.replace("-goto_%s"%number, "")

            splitter = text.split(" ")
            params = []
            for i in range(len(splitter)):
                if i > 0:
                    params.append(splitter[i])

            if has_goto:
                return {"command": splitter[0], "params": params, "goto": has_goto, "goto_page": number}
            else:
                return {"command": splitter[0], "params": params, "goto": has_goto}

        except Exception:
            return False
    else:
        return False


def is_admin(user_id):
    for a_id in admins_id:
        if a_id == user_id:
            return True
    return False


def get_tasks(subject_id):
    q.execute("SELECT * FROM tasks WHERE Subject_ID = '%s'" % subject_id)
    tasks_result = q.fetchall()

    tasks = []
    tasks_info = ""
    for i in range(len(tasks_result)):
        tasks_info += "%s. %s\n" % (i + 1, tasks_result[i][2])
        tasks.append({"id": tasks_result[i][1], "name": tasks_result[i][2]})

    return {"subject_id": subject_id, "tasks": tasks, "tasks_amount": len(tasks_result), "text": tasks_info}


def show_subjects(user_id, page, *args):
    if is_admin(user_id):
        subjects = get_subjects()

    else:
        subjects = get_group(get_student_by_id(user_id).group_id).get_subjects()

    if args:
        command = args[0]
    else:
        command = "!subject"
    msg_k(user_id, list_keyboard(True, subjects["result"], page, "name", command, False, "id"), "Список предметов:\n%s" % subjects["text"])


def show_tasks(subject_id, owner_id, page):
    if not owner_id:
        # Смотрим все задания. Необходимо для управления заданиями.
        tasks = get_tasks(subject_id)

    else:
        # Смотрим задания студента.
        student = get_student_by_id(owner_id)
        tasks = student.get_subject_tasks(subject_id)

    if is_admin(user_id):
        if not owner_id:
            msg_k(user_id, list_keyboard(True, tasks["tasks"], page, "name", "!control_task %s" % subject_id, False, "id"), "Список всех заданий по предмету '%s':\n" %get_subject_name_by_id(subject_id))
        else:
            msg_k(user_id, list_keyboard(True, tasks["tasks"], page, "name", "!task %s %s" % (subject_id, owner_id), False, "id"), "Список заданий %s по предмету '%s'.\n%s" %
                  (student.get_name("gen"), get_subject_name_by_id(subject_id), tasks["text"]))
    else:
        msg_k(user_id, list_keyboard(True, tasks["tasks"], page, "name", "!task %s" % subject_id, False, "id"), "Список заданий по предмету '%s'.\n%s" %
              (get_subject_name_by_id(subject_id), tasks["text"]))

def error_msg(error):
    msg(user_id, "!ОШИБКА:\n%s" %error)

def show_task(subject_id, task_id, owner_id, *see):

    if not owner_id:

        selected_task = admin_control_task(task_id)

        if selected_task:
            buttons = [[get_button("Назначить задание", "positive", "!sign %s" % task_id)],
                       [get_button("Снять задание", "negative", "!unsign %s" % task_id)],
                       [get_button("Редактировать задание", "primary", "!edit_task %s " %task_id)]]

            try:
                msg_resend(user_id, selected_task.get("files"), create_keyboard(True, buttons), "Просмотр задания администратором")
            except vk_api.ApiError:
                msg(user_id, "Произошла ошибка на стороне VK.\nНевозможно отправить запись об этом сообщении. Пересоздайте задание.")
        return

    student = get_student_by_id(owner_id)
    selected_task = student.get_task_by_id(task_id)
    task_description = "id: %s\nНазвание: %s.\nСтатус: %s\n\nСрок выполнения: \n%s\n" % (
        selected_task["id"], selected_task["name"], get_task_text_status(selected_task["status"]),
        get_time(selected_task["end_time"]))

    if is_admin(user_id):

        msg_resend(user_id, selected_task["files"],
                   keyboard_two(True, "Принять решение", "positive", "!accept %s %s" % (owner_id, task_id),
                     "Отклонить решение", "negative", "!decline %s %s" % (owner_id, task_id)),
                   "Задание %s.\n" %(student.get_name("gen")) + task_description)

    else:

        if selected_task["files"] == "":
            attached_keyboard = keyboard_one(True, "Отправить решение", "positive",
                                         "!send %s %s" % (subject_id, task_id))
        else:
            attached_keyboard = keyboard_two(True, "Дополнить своё решение", "positive",
                                         "!send %s %s" % (subject_id, task_id),
                                         "Посмотреть отправленное", "primary",
                                         "!see %s %s" % (subject_id, task_id))

        if see:
            attached_keyboard = None

        msg_resend(user_id, selected_task["task_files"], attached_keyboard, task_description)
        if see:
            msg_resend(user_id, selected_task["files"],
                       keyboard_one(True, "Дополнить своё решение", "positive", "!send %s %s" % (subject_id, task_id)),
                       "Ваше решение для задания.")

def request_handler(request):
    orginal_request = request
    request = request.lower()

    if request == "!menu":
        if student.status != "":
            student.update_status("")

        if student.additional_status != "":
            student.update_additional_status("")

        if student.waiting_input:
            student.wait_input(0)

        menu(student.id, "Возвращаем вас в меню.")
        return


    commander = get_command(request)

    if commander:
        command = commander["command"]
        params = commander["params"]
        has_goto = commander["goto"]
        if has_goto:
            goto = commander["goto_page"]
        else:
            goto = 0
    else:
        if not student.waiting_input:
            return
        else:
            if student.status == "sending-files":
                student.add_to_send(event.object["id"])
                msg_resend_nokey(user_id, event.object["id"], "Сообщение принятно!")
                return

    if command == "!subjects":
        show_subjects(user_id, goto)

    elif command == "!subject":
        show_tasks(params[0], user_id, goto)

    elif command == "!task":
        if has_goto:
            show_tasks(params[0], user_id, goto)
        else:
            if len(params) == 2:
                show_task(subject_id = params[0], task_id=params[1], owner_id=user_id)
            else:
                error_msg("not_enough_params")

    elif command == "!see":
        if len(params) == 2:
            show_task(params[0], params[1], user_id, True)

    elif command == "!send":
        if len(params) == 2:
            if student.get_task_by_id(params[1]):
                student.update_status("sending-files")
                msg_k(user_id,keyboard_two(False, "Сохранить и отправить", "positive", "!commit %s" % params[1], "Отменить", "negative", "!menu"),
                      "Отправляйте сообщения с заданиями.\nКогда закончите, нажмите на кнопку: \n[Сохранить и отправить].")
                student.wait_input(1)

    elif command == "!commit" and student.status == "sending-files":
        if student.additional_status != "":
            if len(params) == 1:
                student.transfer_to_send(params[0])
                student.update_status("")
                menu(user_id, "Все файлы загружены и отправлены.")
        else:
            error_msg("not_uploaded")

    elif command == "!delete":
        msg(student.id, "Deleted!")
        delete_user(student.id)

def show_groups(subject_id, page):
    msg_k(user_id, list_keyboard(True, get_groups_by_subject(subject_id), page, 0, "!group %s" %subject_id, False, 0), "Список групп по предмету '%s':\n"%get_subject_name_by_id(subject_id))

def admin_get_groups(subject_id, goto):
    group = get_groups_by_subject(subject_id)
    if group:
        msg_k(user_id, list_keyboard(True, group.get("group_names"), goto, "name", "!group %s" % subject_id, False, "name"),
              "Список групп по предмету '%s':\n %s" % (group.get("name"), group.get("text")))
    else:
        error_msg("incorrect subject")


def admin_get_student_tasks(subject_id, group_id, goto):
    group = get_group(group_id)
    if group:
        students = group.get_students_info(subject_id)
        msg_k(user_id,
              list_keyboard(True, students.get("students"), goto, "name", "!student %s %s" % (subject_id, group_id), False,
                            "id"), "Список студентов %s \nпо предмету '%s':\n\n %s" % (group.id, get_subject_name_by_id(subject_id), students.get("text")))
    else:
        error_msg("incorrect group_id")


def admin_create_group():
    if admin.additional_status == "":
        if not get_group(request):
            msg(admin.id, "Хорошо! Теперь, придумайте пароль для группы.")
            admin.update_additional_status(request)
        else:
            msg(admin.id, "Ошибка. Группа с названием (id): %s уже существует." % request)
            return
    else:
        q.execute("INSERT INTO group_info (Group_ID, Group_Password, Tasks) Values ('%s', '%s', '')" % (
        admin.additional_status, request))
        connection.commit()

        msg_k(admin.id,
              admin_menu_keyboard(),
              "Отлично. Группа создана!\nЛогин (id): %s\nПароль: %s" % (admin.additional_status, request))
        admin.clear()


def admin_create_subject():
    if len(request) < 3:
        msg(admin.id, "Название предмета должно состоять минимум из 3 символов.")
        return

    all_subjects = get_subjects().get("result")
    for subject in all_subjects:
        if request.lower() == subject["name"].lower():
            msg(admin.id, "Ошибка. Предмет с названием: '%s' уже существует." % request)
            return

    q.execute("INSERT INTO subject (Subject_Name) Values ('%s')" % request)
    connection.commit()
    msg_k(admin.id, admin_menu_keyboard(), "Отлично. Предмет '%s' создан!" % request)
    admin.clear()

def admin_create_task(*params):
    adm_status = str(admin.status).replace("create_task", "")

    if params:
        if get_subject_name_by_id(params[0][0]):
            admin.create_task(adm_status, params[0][0])
            msg_k(admin.id,
                  admin_menu_keyboard(), "Задание создано. \nЧтобы его назначить зайдите в управление группами.")
        else:
            error_msg("no subject found")

    elif adm_status == "":
        if request == "!commit":
            if admin.additional_status != "":
                admin.update_status("create_taskname")
                msg_k(admin.id, keyboard_one(False, "Отмена", "negative", "!menu"), "Файлы загружены. Вы можете изменить их, редактировав сообщение.\n\nТеперь, укажите имя задания.\nНапример: Простое задание.")

            else:
                msg(admin.id, "К сожалению, нет считанных сообщений.\nПопробуйте разбить сообщение на несколько.")
        else:
            if not request.startswith("!"):
                msg_resend(admin.id, event.object["id"],
                           keyboard_two(False, "Сохранить", "positive", "!commit", "Отмена", "negative",
                                        "!menu"), "Сообщение принято!")

                admin.add_to_send(event.object["id"])

    elif adm_status == "name":
        if request.startswith("!"):
            msg(admin.id, "Нельзя использовать ! в начале названия задания.")
            return
        else:
            q.execute("SELECT * FROM tasks WHERE Task_Name = '%s' " % request)
            found = q.fetchall()
            if len(found) == 0:
                admin.update_status("create_task%s"%request)
                msg(admin.id, "Отлично! Задание с названием: '%s' уже почти создано."%request)
                show_subjects(admin.id, 0)
                return
            else:
                msg(admin.id, "'%s' уже используется. Пожалуйста назовите это задание по-другому." % request)


def group_control(group):
    buttons = [
        [get_button("+ Задание", "positive", "!sign_task %s" % group.id), get_button("- Задание", "negative", "!unsign_task %s" % group.id)],
        [get_button("+ Предмет", "primary", "!sign_subject %s" % group.id), get_button("- Предмет", "negative", "!unsign_subject %s"%group.id)],
        [get_button("Настройки группы '%s'"%group.id, "secondary", "!edit_group %s" % group.id)]
    ]

    msg_k(user_id, create_keyboard(True, buttons), "Группа: '%s'\nПредметы группы:\n%s"% (group.id, group.get_subjects().get("text")))


def admin_create_keyboard():
    buttons = [[get_button("Создать задание", "primary", "!create_task"), get_button("Создать группу", "primary", "!create_group")],
               [get_button("Создать предмет", "secondary", "!create_subject")], [get_button("<-- Назад", "negative", "!menu")]]
    return create_keyboard(False, buttons)


def admin_menu_keyboard():
    buttons = [[get_button("Проверить задания", "positive", "!subjects")],
               [get_button("Управление", "primary", "!control"), get_button("Создать", "secondary", "!create")]]

    return create_keyboard(False, buttons)

def setting_date(string_date):
    try:
        if string_date.__contains__("/"):
            string_date = string_date.replace("/", ".")
        return time.mktime(datetime.strptime(string_date, "%d.%m.%Y %H:%M").timetuple())
    except Exception:
        return False


def admin_request_handler(request):
    if request == "!menu":
        admin.clear()
        msg_k(admin.id, admin_menu_keyboard(), "Возвращаем вас в меню.")
        return
    commander = get_command(request)

    if commander:
        command = commander["command"]
        params = commander["params"]
        has_goto = commander["goto"]
        if has_goto:
            goto = commander["goto_page"]
        else:
            goto = 0
    else:
        command = ""

    if admin.waiting_input:
        if admin.status == "set_date":
            date = setting_date(request)
            if date:
                extracting_data = admin.additional_status.split(" <_< ")
                group = get_group(extracting_data[0])
                if group:
                    task = get_task_by_id(extracting_data[1])
                    if task:
                        group.add_task(task.get("id"), date, task.get("files"))
                        msg_k(user_id, admin_menu_keyboard(), "Задание '%s' было добавлено для группы '%s'." %(task.get("name"), extracting_data[0]))

                else:
                    msg_k(user_id, admin_menu_keyboard(), "Что-то пошло не так. Сообщите об этой ошибке.")

                admin.clear()
            else:
                msg(user_id, "Неверный формат ввода.\n дд/мм/гггг чч:мм\nВы ввели: %s" %request)

            return


        elif admin.status.startswith("create_task"):
            if command == "!subject":
                if not has_goto:
                    admin_create_task(params)
                    return
            else:
                admin_create_task()

        elif admin.status == "create_group":
            admin_create_group()
            return
        elif admin.status == "create_subject":
            admin_create_subject()
            return

    if command == "!subjects":
        show_subjects(user_id, goto)

    elif command == "!subject":
        if len(params) == 1:
            admin_get_groups(params[0], goto)
        elif has_goto:
            show_subjects(user_id, goto)

    elif command == "!group":
        if len(params) == 2:
            admin_get_student_tasks(params[0], params[1], goto)

        elif len(params) == 1:
            if has_goto:
                admin_get_groups(params[0], goto)

    elif command == "!student":
        if len(params) == 3:
            student = get_student_by_id(params[2])
            if student:
                show_tasks(params[0], params[2], goto)
            else:
                error_msg("incorrect user")

        elif len(params) == 2:
            if has_goto:
                admin_get_student_tasks(params[0], params[1], goto)

    elif command == "!task":
        if len(params) == 3:
            show_task(params[0], params[2], params[1])
        elif len(params) == 2:
            if has_goto:
                show_tasks(params[0], params[1], goto)

    elif command == "!decline":
        if len(params) == 2:
            if get_student_by_id(params[0]):
                update_task_status(params[0], params[1], 0)
                msg(admin.id, "Вы отклонили решение %s, по заданию с id: %s" %(get_vk_name(params[0], "gen"), params[1]))
            else:
                error_msg("incorrect user")

    elif command == "!accept":
        if len(params) == 2:
            if get_student_by_id(params[0]):
                update_task_status(params[0], params[1], 2)
                msg(admin.id, "Вы приняли решение %s, по заданию с id: %s" %(get_vk_name(params[0], "gen"), params[1]))
            else:
                error_msg("incorrect user")

    elif command == "!create":
        msg_k(admin.id, admin_create_keyboard(), "Вы можете создать:\n1. Задание (!create_task)\n2. Группу (!create_group)\n3. Предмет (!create_subject)")

    elif command == "!control":
        msg_k(admin.id, control_keyboard(), "Панель управления.\nЗдесь вы можете изменить различные параметры групп, предметов и заданий.")

    elif command == "!create_task":
        admin.wait_input(True)
        admin.update_status("create_task")
        msg_k(admin.id, keyboard_one(False, "Отмена", "negative", "!menu"), "Отправляйте сообщения с заданием.\nКогда вы закончите, нажмите на кнопку: [Сохранить]\nИли: !commit")

    elif command == "!create_group":
        admin.wait_input(True)
        admin.update_status("create_group")
        msg_k(admin.id, keyboard_one(False, "Отмена", "negative", "!menu"), "Напишите название (id) группы.\nНапример: ikpi93.")

    elif command == "!create_subject":
        admin.wait_input(True)
        admin.update_status("create_subject")
        msg_k(admin.id, keyboard_one(False, "Отменить", "negative", "!menu"), "Напишите название для нового предмета.")

    elif command == "!control_group":
        if has_goto:
            msg_k(user_id, list_keyboard(True, get_groups(), goto, 0, "!control_group", True, 0), "Список всех групп:")

        if len(params) == 1:
            group = get_group(params[0])
            if group:
                group_control(group)
        elif len(params) == 0:
            msg_k(user_id, list_keyboard(True, get_groups(), goto, 0, "!control_group", True, 0), "Список всех групп:")

    elif command == "!group_task":
        if len(params) == 1:
            group = get_group(params[0])
            if get_group(params[0]):
                msg_k(user_id, keyboard_two(True, "Назначить задание", "positive", "!group_sign %s" % params[0],
                                            "Снять задание", "negative", "!group_unsign %s" %params[0]), "Управление заданиями '%s'.\n%s" % (params[0],group.get_tasks().get("text")))
    elif command == "!esubject":
        if has_goto:
            show_subjects(admin.id, goto, "!esubject")
        else:
            if len(params) == 1:
                if get_subject_name_by_id(params[0]):
                    show_tasks(params[0], 0, goto)
            elif len(params) == 0:
                show_subjects(admin.id, goto, "!esubject")

    elif command == "!control_task":
        if has_goto:
            show_tasks(params[0], 0, goto)
        else:
            if len(params) == 2:
                show_task(params[0], params[1], 0)

    elif command == "!unsign_subject":
        if len(params) >= 1:
            group = get_group(params[0])
            if not group:
                error_msg("wrong group")
                return

        if len(params) == 1:
            haved_tasks = group.get_subjects()
            msg_k(admin.id, list_keyboard(True, haved_tasks.get("result"), goto, "name", "!unsign_subject %s" % group.id, False, "id"),
                  "Назначенные предметы для группы '%s':\n" % group.id + haved_tasks.get("text"))

        elif len(params) == 2:
            if get_subject_name_by_id(params[1]):
                group.remove_subject(params[1])
                msg(admin.id, "Вы успешно удалили '%s' из группы '%s'!" % (get_subject_name_by_id(params[1]), group.id))
            else:
                error_msg("wrong subject id")

    elif command == "!sign_subject":
        if len(params) >= 1:
            group = get_group(params[0])
            if not group:
                error_msg("wrong group")
                return

        if len(params) == 1:
            unhaved_tasks = group.get_unhaved_subjects()
            msg_k(admin.id, list_keyboard(True, unhaved_tasks.get("result"), goto, 1, "!sign_subject %s" % group.id, False, 0),
                  "Неназначенные предметы для группы '%s':\n" % group.id + unhaved_tasks.get("text"))

        elif len(params) == 2:
            if get_subject_name_by_id(params[1]):
                group.add_subject(params[1])
                msg(admin.id, "Вы успешно добавили '%s' в группу '%s'!" % (get_subject_name_by_id(params[1]), group.id))
            else:
                error_msg("wrong subject id")

    elif command == "!edit_task":
        print("Edit task!")

    elif command == "!sign_task":
        if 1 <= len(params) <= 2:
            group = get_group(params[0])
            if group:
                unhave = group.get_unhave_tasks()
                if len(params) == 1:
                    msg_k(user_id,list_keyboard(True, unhave.get("result"), goto, 2, "!sign_task %s"%params[0], False, 1),
                          "Возможные задания '%s':\n\n"%params[0] + unhave.get("text"))
                else:
                    admin.update_status("set_date")
                    admin.update_additional_status("%s <_< %s" % (str(params[0]), str(params[1])))
                    admin.wait_input(True)
                    msg_k(user_id, keyboard_one(False, "Отмена", "negative", "!menu"), "Введите полную дату - конец срока сдачи.\n(например: 31.03.2020 23:59)")

    elif command == "!unsign_task":
        if 1 <= len(params) <= 2:
            group = get_group(params[0])

            if group:
                have = group.get_have_tasks()
                if len(params) == 1:
                    msg_k(user_id,
                          list_keyboard(True, have.get("result"), goto, 2, "!unsign_task %s" % params[0], False, 1),
                          "❗️Выберите задание на УДАЛЕНИЕ из группы '%s':\n\n" % params[0] + have.get("text"))
                else:
                    group.remove_task(params[1])
                    msg_k(user_id, admin_menu_keyboard(), "Задание c id: [%s] для '%s' было удалено." % (params[1], params[0]))

    elif command == "!delete":
        msg(admin.id, "Deleted!")
        delete_user(admin.id)

    elif command == "!test":
        msg(user_id, setting_date(params[0] + " " + params[1]))



def update_task_status(student_id, task_id, status):
    q.execute("UPDATE user_tasks SET Status = '%s' WHERE User_ID = '%s' AND Task_ID = '%s'"%(status, student_id, task_id))
    connection.commit()


def testing():
    connection = pymysql.connect(host=DB_Host, user=DB_Username, password=DB_Password, db=DB_Name)
    q = connection.cursor()
    q.execute("DELETE * FROM user_info WHERE User_ID = '%s'")
    group = get_group("ikpi93")
    print(group.task_ids)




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

            #connection = sql.connect("math.sqlite3", check_same_thread=False)
            connection = pymysql.connect(host=DB_Host, user=DB_Username, password=DB_Password, db = DB_Name)
            q = connection.cursor()
            q.execute("SELECT * FROM user_info WHERE User_ID = '%s'" % (user_id))
            user_data = q.fetchall()
            if not len(user_data) > 0:
                # Если пользователь не зарегестирован, то проверяем его сообщение на корректный ввод рег. данных:
                if request.startswith("!register ") and request.__contains__(" "):
                    if not is_admin(user_id):
                            register_user()
                    else:
                        q.execute(
                            "INSERT INTO user_info (User_ID, Group_ID, Status, Additional_Status) VALUES ('%s', '%s', '%s', '%s')" % (
                            user_id, "admin", "", ""))
                        connection.commit()
                        msg_k(user_id, admin_menu_keyboard(), "Панель администратора")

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
