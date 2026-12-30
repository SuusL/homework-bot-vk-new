import logging
import os
import random
import sys
import time
from http import HTTPStatus

import requests
import vk_api
from dotenv import load_dotenv

from exceptions import (
    APIRequestError,
    TokensAbsenceError,
    UnknownStatusError,
)

load_dotenv()

PRACTICUM_TOKEN = os.getenv('PRACTICUM_TOKEN')
VK_TOKEN = os.getenv('VK_TOKEN')
VK_USER_ID = os.getenv('VK_USER_ID')

RETRY_PERIOD = 600
ENDPOINT = 'https://practicum.yandex.ru/api/user_api/homework_statuses/'
HEADERS = {'Authorization': f'OAuth {PRACTICUM_TOKEN}'}


HOMEWORK_VERDICTS = {
    'approved': 'Работа проверена: ревьюеру всё понравилось. Ура!',
    'reviewing': 'Работа взята на проверку ревьюером.',
    'rejected': 'Работа проверена: у ревьюера есть замечания.'
}


def check_tokens():
    """Проверяет наличие токенов в переменных окружения."""
    names = ('PRACTICUM_TOKEN', 'VK_TOKEN', 'VK_USER_ID')
    missing = [name for name in names if not globals()[name]]
    if missing:
        logging.critical(
            f'Отсутствуют переменные окружения: {", ".join(missing)}.'
        )
    else:
        logging.debug('Все переменные окружения найдены.')
    return not missing


def send_message(vk, message):
    """Отправляет сообщения в ВК от имени сообщества."""
    try:
        vk.messages.send(
            user_id=VK_USER_ID,
            message=message,
            random_id=random.randint(0, 100000)
        )
    except Exception as error:
        logging.error(f'Не удалось отправить сообщение: {error}.')
        return False
    logging.debug(f'Отправлено сообщение: "{message}".')
    return True


def get_api_answer(timestamp):
    """Получает ответ от API Практикум.Домашка."""
    try:
        logging.debug(f'Отправка запроса к {ENDPOINT} с параметрами: '
                      f'from_date={timestamp}.')
        response = requests.get(
            ENDPOINT,
            headers=HEADERS,
            params={'from_date': timestamp},
            timeout=30,
        )
    except requests.RequestException as error:
        raise ConnectionError(
            f'API ({ENDPOINT}) недоступен, from_date={timestamp}. '
            f'Ошибка: {error}.'
        )
    if response.status_code != HTTPStatus.OK:
        raise APIRequestError(
            f'API ({ENDPOINT}) вернул код {response.status_code}, '
            f'from_date={timestamp}.')
    logging.debug('Ответ от API Практикум.Домашка успешно получен.')
    return response.json()


def check_response(response):
    """Проверяет ключи homeworks в ответе API."""
    logging.debug('Начало проверки ответа API.')
    if not isinstance(response, dict):
        raise TypeError(f'Тип данных ответа API неверный: {type(response)}. '
                        'Ожидался dict.')
    if 'homeworks' not in response:
        raise KeyError(
            'В ответе API отсутствует ключ homeworks.'
        )
    if not isinstance(response['homeworks'], list):
        raise TypeError('Тип данных ключа homeworks: '
                        f'{type(response["homeworks"])}. Ожидался list.'
                        )
    logging.debug('Проверка ответа API успешно завершена.')


def parse_status(homework):
    """Получает текущий статус проверки проекта."""
    logging.debug('Начало получения статуса проверки проекта.')
    missing = [
        key for key in ('homework_name', 'status') if key not in homework
    ]
    if missing:
        raise KeyError(
            f'Отсутствуют требуемые ключи в ответе API: {", ".join(missing)}.'
        )
    status = homework['status']
    if status not in HOMEWORK_VERDICTS:
        raise UnknownStatusError(
            f'Неожиданный статус проверки проекта: {status}.'
        )
    homework_name = homework['homework_name']
    verdict = HOMEWORK_VERDICTS[status]
    logging.debug('Статус проверки проекта получен.')
    return f'Изменился статус проверки работы "{homework_name}". {verdict}'


def main():
    """Основная логика работы бота."""
    if not check_tokens():
        raise TokensAbsenceError(
            'Отсутствуют обязательные переменные окружения!'
        )
    vk_session = vk_api.VkApi(token=VK_TOKEN)
    vk = vk_session.get_api()
    timestamp = int(time.time())
    last_message = ''

    while True:
        try:
            response = get_api_answer(timestamp)
            check_response(response)
            homeworks = response['homeworks']
            if not homeworks:
                logging.debug('Новых статусов нет.')
            else:
                logging.debug('Обнаружено обновление статуса проекта.')
                message = parse_status(homeworks[0])
                if not send_message(vk, message):
                    continue
                last_message = message
            timestamp = response.get('current_date', int(time.time()))
        except Exception as error:
            message = f'Сбой в работе программы: {error}.'
            logging.error(message)
            if message != last_message and send_message(vk, message):
                last_message = message
        finally:
            time.sleep(RETRY_PERIOD)


if __name__ == '__main__':
    logging.basicConfig(
        format=('%(asctime)s - %(levelname)s - '
                '%(funcName)s:%(lineno)d - %(message)s'),
        level=logging.DEBUG,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('main.log', mode='w', encoding='utf-8'),
        ],
    )
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    main()
