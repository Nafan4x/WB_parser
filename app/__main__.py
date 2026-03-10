import asyncio

from app.worker.coordinator import Coordinator
from app.config import config
from loguru import logger


async def main():
    coordinator = Coordinator(
        query=config.QUERY,
        workers=int(config.WORKERS),
        filename="test.xlsx"
    )
    try:
        await coordinator.run()
    except KeyboardInterrupt:
        print("\nПрограмма остановлена пользователем (Ctrl+C)")
    except Exception as e:
        logger.exception(f"Критическая ошибка: {e}")


if __name__ == "__main__":
    asyncio.run(main())
