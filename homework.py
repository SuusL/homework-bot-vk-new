from dotenv import load_dotenv
import logging
import os
import random
import requests
import sys
import time

import vk_api

from exceptions import (APIRequestError,
                        APIResponseKeysError,
                        TokensAbsenceError,
                        UnknownStatusError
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
        message = f'Отсутствуют переменные окружения: {", ".join(missing)}'
        logging.critical(message)
        raise TokensAbsenceError('Необходимо обновить переменные в .env')
    logging.debug('Все переменные окружения найдены.')


def send_message(vk, message):
    """Отправляет сообщения в ВК от имени сообщества."""
    try:
        vk.messages.send(
            user_id=VK_USER_ID,
            message=message,
            random_id=random.randint(0, 100000)
        )
    except Exception as error:
        logging.error(f'Не удалось отправить сообщение: {error}')
        return False
    logging.debug(f'Сообщение отправлено: {message}')
    return True


def get_api_answer(timestamp):
    """Получает ответ от API Практикум.Домашка."""
    try:
        response = requests.get(
            ENDPOINT,
            headers=HEADERS,
            params={'from_date': timestamp},
            timeout=30,
        )
    except requests.RequestException as error:
        raise APIRequestError(f'API недоступен: {error}')
    if response.status_code != 200:
        raise APIRequestError(f'API вернул код {response.status_code}')
    logging.debug('Ответ от API успешно получен.')
    return response.json()


def check_response(response):
    """Проверяет ключи homeworks и current_date в ответе API."""
    if not isinstance(response, dict):
        raise TypeError('Ответ API не является словарём')
    keys = ('homeworks', 'current_date')
    missing = [key for key in keys if key not in response]
    if missing:
        raise APIResponseKeysError(
            f'Отсутствуют требуемые ключи в ответе API: {", ".join(missing)}'
        )
    if not isinstance(response['homeworks'], list):
        raise TypeError('homeworks не является списком')
    logging.debug('Ключи в ответе API найдены.')


def parse_status(homework):
    """Получает текущий статус проверки проекта."""
    missing = [
        key for key in ('homework_name', 'status') if key not in homework
    ]
    if missing:
        raise APIResponseKeysError(
            f'Отсутствуют требуемые ключи в ответе API: {", ".join(missing)}'
        )
    status = homework['status']
    if status not in HOMEWORK_VERDICTS:
        raise UnknownStatusError(
            f'Неожиданный статус проверки проекта: {status}'
        )
    homework_name = homework['homework_name']
    verdict = HOMEWORK_VERDICTS[status]
    logging.debug('Статус проверки проекта получен.')
    return f'Изменился статус проверки работы "{homework_name}". {verdict}'


def main():
    """Основная логика работы бота."""
    check_tokens()
    vk_session = vk_api.VkApi(token=VK_TOKEN)
    vk = vk_session.get_api()
    timestamp = int(time.time()) - 2592000
    last_message = ''

    while True:
        try:
            response = get_api_answer(timestamp)
            check_response(response)
            homeworks = response['homeworks']
            if not homeworks:
                logging.debug('Новых статусов нет')
            else:
                message = parse_status(homeworks[0])
                if message != last_message and send_message(vk, message):
                    last_message = message
        except Exception as error:
            message = f'Сбой в работе программы: {error}.'
            logging.error(message)
            if message != last_message and send_message(vk, message):
                last_message = message
        finally:
            time.sleep(RETRY_PERIOD)


if __name__ == '__main__':
    logging.basicConfig(
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        level=logging.DEBUG,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('main.log', mode='w', encoding='utf-8'),
        ],
    )
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    main()
