import re

import scrapy
from scrapy.http import HtmlResponse
from jobparser.items import JobparserItem


class HhruSpider(scrapy.Spider):
    name = 'hhru'
    allowed_domains = ['hh.ru']
    start_urls = ['https://izhevsk.hh.ru/search/vacancy?area=1&search_field=name&search_field=company_name&search_field=description&text=python&items_on_page=20&no_magic=true&L_save_area=true',
                  'https://izhevsk.hh.ru/search/vacancy?area=2&search_field=name&search_field=company_name&search_field=description&text=python&items_on_page=20&no_magic=true&L_save_area=true']

    max_pages = 3   # сколько страниц выдачи обходить для каждой стартовой ссылки

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.seen = set()

    def parse(self, response: HtmlResponse):
        page = response.meta.get('page', 1)
        next_page = response.xpath("//a[@data-qa='pager-next']/@href").get()
        if next_page and page < self.max_pages:
            yield response.follow(next_page, callback=self.parse, meta={'page': page + 1})

        # ссылки на вакансии (hh то называет заголовок vacancy-serp__vacancy-title, то serp-item__title)
        links = response.xpath(
            "//*[@data-qa='vacancy-serp__vacancy-title' or @data-qa='serp-item__title']/ancestor-or-self::a/@href"
            " | //*[@data-qa='serp-item__title']//a/@href"
        ).getall()
        for link in links:
            m = re.search(r'/vacancy/(\d+)', link)
            if not m:               # рекламные ссылки-редиректы без ID пропускаем
                continue
            vacancy_url = f'https://hh.ru/vacancy/{m.group(1)}'
            if vacancy_url in self.seen:
                continue
            self.seen.add(vacancy_url)
            yield response.follow(vacancy_url, callback=self.vacancy_parse)

    def vacancy_parse(self, response: HtmlResponse):
        name = ' '.join(' '.join(response.xpath("//h1//text()").getall()).split())
        salary = response.xpath("//*[@data-qa='vacancy-salary']//text()").getall()
        url = response.url.split('?')[0]
        yield JobparserItem(name=name, salary=salary, url=url)
