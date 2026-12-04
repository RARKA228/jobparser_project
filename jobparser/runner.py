from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings

from jobparser.spiders.hhru import HhruSpider
from jobparser.spiders.sjru import SjruSpider

if __name__ == '__main__':
    # CrawlerProcess сам подбирает нужный reactor, поэтому работает в любой версии Scrapy
    process = CrawlerProcess(get_project_settings())
    process.crawl(HhruSpider)
    process.crawl(SjruSpider)
    process.start()
