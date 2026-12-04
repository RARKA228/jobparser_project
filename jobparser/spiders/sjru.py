import json
import re

import scrapy
from scrapy.http import HtmlResponse
from jobparser.items import JobparserItem

# ссылка на вакансию Superjob: /vakansii/nazvanie-12345678.html
LINK_RE = re.compile(r'/vakansii/[^?#"\s]*-\d+\.html')
CURRENCY_MARKERS = ('₽', 'руб', '$', '€', '₸')


class SjruSpider(scrapy.Spider):
    name = 'sjru'
    allowed_domains = ['superjob.ru']
    start_urls = ['https://www.superjob.ru/vacancy/search/?keywords=python']

    max_pages = 3   # сколько страниц выдачи обходить

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.seen = set()

    def parse(self, response: HtmlResponse):
        page = response.meta.get('page', 1)
        found = 0
        for href in response.xpath("//a[contains(@href, '/vakansii/')]/@href").getall():
            if not LINK_RE.search(href):
                continue
            link = response.urljoin(href.split('?')[0])
            if link in self.seen:
                continue
            self.seen.add(link)
            found += 1
            yield response.follow(link, callback=self.vacancy_parse)

        if not found:
            self.logger.warning('Вакансии не найдены (капча, 403 или другая вёрстка): %s', response.url)
        elif page < self.max_pages:
            next_url = f'{self.start_urls[0]}&page={page + 1}'
            yield response.follow(next_url, callback=self.parse, meta={'page': page + 1})

    def vacancy_parse(self, response: HtmlResponse):
        name = ' '.join(' '.join(response.xpath('//h1//text()').getall()).split())
        salary = self.salary_from_jsonld(response) or self.salary_from_html(response)
        url = response.url.split('?')[0]
        yield JobparserItem(name=name, salary=salary, url=url)

    def salary_from_jsonld(self, response):
        """Зарплата из микроразметки JobPosting (если она есть на странице).
        Возвращает список из одной строки вида 'от 100000 до 150000 RUB' или None."""
        for raw in response.xpath("//script[@type='application/ld+json']/text()").getall():
            try:
                data = json.loads(raw)
            except ValueError:
                continue
            for obj in (data if isinstance(data, list) else [data]):
                if not isinstance(obj, dict) or obj.get('@type') != 'JobPosting':
                    continue
                base = obj.get('baseSalary')
                if not isinstance(base, dict):
                    continue
                val = base.get('value') if isinstance(base.get('value'), dict) else {}
                cur = base.get('currency') or ''

                def num(x):
                    try:
                        return int(float(x)) or None
                    except (TypeError, ValueError):
                        return None

                lo, hi, single = num(val.get('minValue')), num(val.get('maxValue')), num(val.get('value'))
                if lo and hi:
                    return [f'от {lo} до {hi} {cur}']
                if lo:
                    return [f'от {lo} {cur}']
                if hi:
                    return [f'до {hi} {cur}']
                if single:
                    return [f'{single} {cur}']
        return None

    def salary_from_html(self, response):
        """Запасной вариант: первый короткий текст с цифрой и знаком валюты после заголовка h1."""
        candidates = response.xpath(
            "//h1/following::*[contains(text(), '₽') or contains(text(), 'руб')"
            " or contains(text(), '$') or contains(text(), '€')][position() <= 5]"
        )
        for el in candidates:
            txt = ' '.join(' '.join(el.xpath('.//text()').getall()).split())
            if txt and len(txt) < 70 and re.search(r'\d', txt):
                return [txt]
        return None
