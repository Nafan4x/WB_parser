import asyncio
from pathlib import Path
from typing import List, Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side


class XLSXWriter:
    """Асинхронный класс для работы с XLSX файлами"""

    def __init__(self, file_path: str, headers: List, sheet_name: str = "Sheet1", buffer_size: int = 100):
        self.file_path = Path(file_path)
        self.headers = headers
        self.sheet_name = sheet_name
        self.buffer_size = buffer_size
        self.lock = asyncio.Lock()
        self.buffer = []  # Буфер для накопления строк

    async def __aenter__(self):
        def _create():
            wb = Workbook()
            ws = wb.active
            ws.title = self.sheet_name
            self._apply_headers(ws)

            wb.save(self.file_path)

        await asyncio.to_thread(_create)
        print(f"Файл {self.file_path} создан")
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    def _apply_headers(self, worksheet):
        worksheet.append(self.headers)

        header_font = Font(name='Arial', size=12, bold=True, color='FFFFFF')
        header_fill = PatternFill(start_color='366092', end_color='366092', fill_type='solid')
        header_alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        header_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )

        # стили
        for col_idx, _ in enumerate(self.headers, 1):
            cell = worksheet.cell(row=1, column=col_idx)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            cell.border = header_border

        # Автоподбор ширины колонок
        for col in worksheet.columns:
            max_length = 0
            column_letter = col[0].column_letter
            for cell in col:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = (max_length + 2)
            worksheet.column_dimensions[column_letter].width = min(adjusted_width, 50)

    async def _flush_chunk(self, chunk: List[List[Any]]):
        def _write():
            if not self.file_path.exists():
                wb = Workbook()
                ws = wb.active
                ws.title = self.sheet_name
                if self.headers:
                    self._apply_headers(ws, self.headers)
            else:
                wb = load_workbook(self.file_path)
                ws = wb[self.sheet_name]

            for row in chunk:
                ws.append(row)

            wb.save(self.file_path)

        await asyncio.to_thread(_write)
        print(f"Записано {len(chunk)} строк")

    async def append_rows(self, rows: List[List[Any]]):
        """
        Добавление строк в файл с накоплением в буфере
        """
        if not rows:
            return

        async with self.lock:
            self.buffer.extend(rows)

            if len(self.buffer) >= self.buffer_size:
                await self._flush_chunk(self.buffer)
                self.buffer = []

    async def close(self):
        async with self.lock:
            if self.buffer:
                await self._flush_chunk(self.buffer)
                self.buffer = []
        print(f"Файл {self.file_path} закрыт")
