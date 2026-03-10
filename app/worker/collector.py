import asyncio

from typing import List, Dict, Optional, Any
from playwright.async_api import BrowserContext

from app.config import config
from loguru import logger


class ProductCollector:
    """Собирает данные о товарах по списку URL."""

    def __init__(self, context: BrowserContext, max_concurrent: int):
        self.context = context
        self.semaphore = asyncio.Semaphore(max_concurrent)

    async def collect(self, urls: List[str]) -> List[Dict[str, Any]]:
        """Ассинхронно собирает данные по всем URL, возвращает список непустых результатов."""
        tasks = [asyncio.create_task(self._worker_wrapper(url)) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        valid_results = []
        for res in results:
            if isinstance(res, Exception):
                logger.error(f"Ошибка в воркере: {res}")
            elif res is not None:
                valid_results.append(res)
        return valid_results

    async def _worker_wrapper(self, url: str) -> Optional[Dict[str, Any]]:
        """Обёртка для вызова worker с семафором"""
        return await self.worker(self.semaphore, self.context, url)

    async def worker(
        self,
        sem: asyncio.Semaphore,
        context: BrowserContext,
        url: str
    ):
        result_dict = None
        async with sem:
            try:
                logger.info(url)

                page = await context.new_page()
                page.set_default_timeout(config.TIMEOUT * 1000)

                async with page.expect_request("**/card.json") as request_info:
                    await page.goto(url, wait_until="domcontentloaded")

                price_element = page.locator('xpath=//ins').first
                price = await price_element.text_content()

                rating_element = page.locator('[class*="productReviewRating"]')
                rating = await rating_element.text_content()

                photo_element = page.locator('img[loading*="eager"]').first
                photo_src = await photo_element.get_attribute("src")
                _, _, cdn_server, vol, part, _, _, _, _ = photo_src.split('/')
                vol = vol.replace('vol', '')
                part = part.replace('part', '')

                request = await request_info.value
                response = await request.response()

                re_json = await response.json()

                article = re_json.get('nm_id')

                photos = self._get_photos(re_json, cdn_server, vol, part, article)
                options = self._get_options(re_json)

                brand_name = re_json.get('selling').get('brand_name')
                sizes = self._get_size(re_json)

                if len(rating.split('  ·  ')) == 2:
                    rating, count_feedback = rating.split('  ·  ')
                else:
                    rating, count_feedback = 'Нет оценок', 'Нет оценок'

                result_dict = {
                    'url': f"https://www.wildberries.ru/catalog/{article}/detail.aspx",
                    'article': article,
                    'name': re_json.get('imt_name'),
                    'price': price.replace('\xa0', ''),
                    'description': re_json.get('description'),
                    'photos': photos,
                    'options': options,
                    'brand_name': brand_name if brand_name else '-',
                    'brand_url': f"https://www.wildberries.ru/brands/{brand_name.lower()}" if brand_name else '-',
                    'sizes': sizes,
                    'rating': rating,
                    'count_feedback': count_feedback
                }

            except Exception as e:
                logger.error(f"Необработанная ошибка при обработке {url}: {e}")
                return None

            finally:
                await page.close()
                return result_dict

    def find_price(self, obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                if key == 'price':
                    return value
                result = self.find_price(value)
                if result is not None:
                    return result

        elif isinstance(obj, (list, tuple, set)):
            for item in obj:
                result = self.find_price(item)
                if result is not None:
                    return result
        return None

    def _get_photos(self, re_json, cdn_server, vol, part, article) -> str:
        media = re_json.get('media')
        photo_count = media.get('photo_count')
        best_qual_photos = media.get('best_qualities_photos')
        photos = []
        for photo_id in range(1, photo_count+1):
            if best_qual_photos and photo_id in best_qual_photos:
                photos.append(f'https://{cdn_server}/vol{vol}/part{part}/{article}/images/hq/{photo_id}.webp')
            photos.append(f'https://{cdn_server}/vol{vol}/part{part}/{article}/images/big/{photo_id}.webp')
        return ', '.join(photos)

    def _get_options(self, re_json) -> str:
        options = re_json.get('options')
        res_options = []
        for i in options:
            res_options.append(f"{i.get('name')}: {i.get('value')}")
        return ', '.join(res_options)

    def _get_size(self, re_json) -> str:
        size_values = re_json.get('sizes_table')
        if size_values:
            size_values = size_values.get('values')
            size_list = []
            for size_item in size_values:
                size_list.append(size_item.get('tech_size'))
            return ', '.join(size_list)
        return '-'
