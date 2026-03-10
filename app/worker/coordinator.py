from loguru import logger
from app.worker.browser import Browser
from app.worker.search import WildberriesSearch
from app.worker.collector import ProductCollector
from app.worker.excel import XLSXWriter


class Coordinator:
    """Координирует весь процесс: поиск, сбор, экспорт."""

    def __init__(self, query: str, workers: int, filename: str):
        self.query = query
        self.workers = workers
        self.filename = filename
        self.headers = [
            'Ссылка на товар',
            'Артикул',
            'Название',
            'Цена',
            'Описание',
            'Ссылки на изображения через запятую',
            'Характеристики',
            'Название селлера',
            'Ссылка на селлера',
            'Размеры товара через запятую',
            'Рейтинг',
            'Количество отзывов'
        ]

    async def run(self):
        logger.info(f'Начинаю выполнение запроса: {self.query}')

        async with Browser() as context:
            # Получаем headers для API через браузер
            search_api = await WildberriesSearch.from_browser_context(context, self.query)

            # Получаем общее количество товаров
            total_items = await search_api.get_total_items()

            if total_items == 0:
                logger.warning("Не удалось определить количество товаров")
                total_pages = 1
            else:
                total_pages = (total_items // 100) + 1
                logger.info(f"Найдено товаров: {total_items}, страниц: {total_pages}")

            collector = ProductCollector(context, self.workers)

            async with XLSXWriter(self.filename, self.headers) as exporter:
                for page in range(1, total_pages + 1):
                    logger.info(f"Обработка страницы {page} из {total_pages}")
                    ids = await search_api.get_page_ids(page)
                    if not ids:
                        logger.warning(f"Не удалось получить ID для страницы {page}, пропускаем")
                        continue

                    urls = [f"https://www.wildberries.ru/catalog/{id}/detail.aspx" for id in ids]
                    results = await collector.collect(urls)

                    # Преобразуем результаты в список списков для Excel
                    rows = [list(item.values()) for item in results if item]
                    await exporter.append_rows(rows)

        logger.success("Сбор данных завершён")
