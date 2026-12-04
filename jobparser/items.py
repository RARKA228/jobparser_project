

import scrapy


class JobparserItem(scrapy.Item):
    name = scrapy.Field()          # наименование вакансии
    salary = scrapy.Field()        # сырой текст зарплаты со страницы (пайплайн разберёт его и удалит)
    salary_min = scrapy.Field()    # зарплата от
    salary_max = scrapy.Field()    # зарплата до
    currency = scrapy.Field()      # валюта (дополнительно)
    url = scrapy.Field()           # ссылка на вакансию
    _id = scrapy.Field()
