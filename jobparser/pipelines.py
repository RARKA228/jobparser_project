

import re

# useful for handling different item types with a single interface
from itemadapter import ItemAdapter
from pymongo import MongoClient


class JobparserPipeline:
    def __init__(self):
        self.client = MongoClient('localhost', 27017, serverSelectionTimeoutMS=5000)
        self.mongo_base = self.client.vacancies1507

    def open_spider(self, spider):
        self.client.admin.command('ping')   # сразу понятная ошибка, если MongoDB не запущена
        # уникальность по ссылке: повторный запуск не создаёт дубликатов
        self.mongo_base[spider.name].create_index('url', unique=True)

    def close_spider(self, spider):
        self.client.close()

    def process_item(self, item, spider):
        # разбираем сырую зарплату на три поля
        item['salary_min'], item['salary_max'], item['currency'] = self.process_salary(item.get('salary'))
        if 'salary' in item:
            del item['salary']

        collection = self.mongo_base[spider.name]
        # есть вакансия с такой ссылкой - обновим, нет - добавим
        collection.update_one({'url': item['url']}, {'$set': ItemAdapter(item).asdict()}, upsert=True)
        return item

    def process_salary(self, salary):
        """Сырой текст зарплаты -> (минимум, максимум, валюта).
        'от 100 000 до 150 000 ₽ на руки' -> (100000, 150000, 'RUB')"""
        if not salary:
            return None, None, None
        if isinstance(salary, (list, tuple)):
            salary = ' '.join(salary)

        text = salary.lower()
        if 'договор' in text or 'не указан' in text:
            return None, None, None

        # служебные фразы убираем, чтобы предлог "до" в "до вычета" не принимался за "зарплата до"
        for phrase in ['до вычета налогов', 'до вычета', 'на руки', 'за месяц',
                       'за вахту', 'за смену', 'в месяц']:
            text = text.replace(phrase, '')

        cur = None
        currency_map = {
            'RUB': ['₽', 'руб', 'rur', 'rub'],
            'USD': ['$', 'usd'],
            'EUR': ['€', 'eur'],
            'KZT': ['₸', 'kzt', 'тенге'],
            'BYN': ['br', 'byn', 'бел'],
        }
        for code, markers in currency_map.items():
            if any(m in text for m in markers):
                cur = code
                break

        cleaned = text.replace('\u202f', '').replace('\xa0', '').replace(' ', '')
        numbers = [int(n) for n in re.findall(r'\d+', cleaned)]
        if not numbers:
            return None, None, cur

        if len(numbers) >= 2:
            return numbers[0], numbers[1], cur
        if 'от' in cleaned:
            return numbers[0], None, cur
        if 'до' in cleaned:
            return None, numbers[0], cur
        return numbers[0], numbers[0], cur
