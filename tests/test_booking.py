import pytest
from playwright.sync_api import Page, expect
from datetime import date, timedelta

# Константы
SUCCESS_TEXT = "Бронирование создано"
FORM_ERROR_TEXT = "Проверьте, пожалуйста, заполнение формы."

# Значения атрибута name полей формы
ALL_FIELDS = ("room", "date", "startTime", "endTime", "participants", "name", "email")


# Общий класс страницы бронирования
class BookingForm:
    def __init__(self, page: Page):
        self.page = page

    # Открыть страницу бронирования и проверить, что она загрузилась
    def open(self, base_url: str):
        response = self.page.goto(base_url, wait_until="domcontentloaded")
        if response is None or not response.ok:
            pytest.fail("Страница бронирования не загрузилась")

    # Выбрать переговорную в выпадающем списке
    def select_room(self, room: str):
        self.page.select_option("#room", room) # значения для option: small/medium/large

    # Ввести дату в поле "Дата"
    def fill_date(self, value: str):
        self.page.fill("#date", value) # формат даты: гггг-мм-дд

    # Ввести время в поле "Начало"
    def fill_start_time(self, value: str):
        self.page.fill("#start-time", value) # формат времени: чч:мм

    # Ввести время в поле "Окончание"
    def fill_end_time(self, value: str):
        self.page.fill("#end-time", value) # формат времени: чч:мм

    # Ввести количество человек в поле "Участники"
    def fill_participants(self, value: str):
        self.page.fill("#participants", value)

    # Ввести имя в поле "Ваше имя"
    def fill_name(self, value: str):
        self.page.fill("#name", value)

    # Ввести адрес в поле "Рабочая почта"
    def fill_email(self, value: str):
        self.page.fill("#email", value)

    # Заполнить все поля формы
    def fill_booking(self, booking: dict):
        self.select_room(booking["room"])
        self.fill_date(booking["date"])
        self.fill_start_time(booking["start_time"])
        self.fill_end_time(booking["end_time"])
        self.fill_participants(booking["participants"])
        self.fill_name(booking["name"])
        self.fill_email(booking["email"])

    # Нажать кнопку "Забронировать"
    def click_submit_btn(self):
        self.page.get_by_role("button", name="Забронировать").click()

    # Получить общее сообщение под формой 
    def get_status_message(self):
        return self.page.locator("#form-status")

    # Получить блок ошибки под полем
    def get_field_error(self, field: str):
        return self.page.locator(f'[data-error-for="{field}"]') # field - значение из ALL_FIELDS


# Вспомогательная функция заполнения полей корректными данными брони
def valid_booking(**overrides) -> dict:
    booking = {
        "room": "medium",
        "date": (date.today() + timedelta(days=1)).isoformat(), # завтрашняя дата, чтобы тест не зависел от времени запуска
        "start_time": "10:00",
        "end_time": "11:00",
        "participants": "6",
        "name": "Тестовое имя",
        "email": "test@company.ru"
    }
    booking.update(overrides)
    return booking


# Тесты


# Тест 1 (позитивный): Успешное бронирование переговорной
def test_successful_booking(page: Page, base_url: str):
    booking_form = BookingForm(page)

    booking = valid_booking()

    # Условие:
    booking_form.open(base_url)

    # Шаг 1: Заполнить и отправить форму с корректными данными
    booking_form.fill_booking(booking)
    booking_form.click_submit_btn()

    # Отображается сообщение с текстом "Бронирование создано"
    expect(booking_form.get_status_message()).to_contain_text(SUCCESS_TEXT)
    # В сообщении указано название комнаты "Средняя"
    expect(booking_form.get_status_message()).to_contain_text("Средняя")
    # В сообщении указана выбранная дата
    expect(booking_form.get_status_message()).to_contain_text(booking["date"])
    # В сообщении указано время "10:00–11:00"
    expect(booking_form.get_status_message()).to_contain_text("10:00–11:00")
    # В сообщении указано имя "Тестовое имя"
    expect(booking_form.get_status_message()).to_contain_text(booking["name"])

    # Ошибок у полей не отображается
    for field in ALL_FIELDS:
        expect(booking_form.get_field_error(field)).to_be_empty()


# Тест 2 (негативный): Отправка формы со значением в поле "Участники", превышающим вместимость комнаты
def test_invalid_booking(page: Page, base_url: str):
    booking_form = BookingForm(page)

    # Условие:
    booking_form.open(base_url)

    # Шаг 1: Выбрать "Малую комнату", указать 5 участников, заполнить остальные поля корректными данными и отправить форму
    booking_form.fill_booking(valid_booking(room="small", participants="5"))
    booking_form.click_submit_btn()

    # У поля "Участники" отображается ошибка "В комнате максимум 4 участника."
    expect(booking_form.get_field_error("participants")).to_have_text("В комнате максимум 4 участника.")
    # Под формой отображается сообщение "Проверьте, пожалуйста, заполнение формы."
    expect(booking_form.get_status_message()).to_have_text(FORM_ERROR_TEXT)
    # Сообщение "Бронирование создано" не отображается
    expect(booking_form.get_status_message()).not_to_contain_text(SUCCESS_TEXT)

    # Ошибок для остальных полей не отображается
    for field in ALL_FIELDS:
        if field != "participants":
            expect(booking_form.get_field_error(field)).to_be_empty()


# Тест 3 (проверка Дефекта 1 из списка наиболее значимых с ожидаемым падением теста): Отправка формы с периодом бронирования менее 30 минут
@pytest.mark.xfail(
    strict=True,
    reason="BUG-01: Бронирование короче 30 минут принимается, длительность не проверяется",
    raises=AssertionError,
)
def test_discovered_defect(page: Page, base_url: str):
    booking_form = BookingForm(page)

    # Условие:
    booking_form.open(base_url)

    # Шаг 1: Указать период бронирования с 10:00 до 10:29 (29 минут), заполнить остальные поля корректными данными и отправить форму
    booking_form.fill_booking(valid_booking(start_time="10:00", end_time="10:29"))
    booking_form.click_submit_btn()

    # У поля "Окончание" отображается ошибка о допустимой длительности
    expect(booking_form.get_field_error("endTime")).not_to_be_empty()
    # Сообщение "Бронирование создано" не отображается
    expect(booking_form.get_status_message()).not_to_contain_text(SUCCESS_TEXT)