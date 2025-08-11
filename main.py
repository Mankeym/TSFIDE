from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import pandas as pd
from io import BytesIO
import xml.etree.ElementTree as ET
from datetime import datetime
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'], # Или "*" для всех доменов (небезопасно для продакшена)
    allow_credentials=True,
    allow_methods=["*"],  # Или конкретные методы: ["GET", "POST"]
    allow_headers=["*"],
)


@app.get("/")
async def root(file: UploadFile):
    return {"filename": file.filename}

@app.post("/file")
async def upload_and_process(file: UploadFile = File(...)):
    # Проверяем расширение файла
    if not file.filename.endswith(('.csv', '.xlsx', '.xls')):
        raise HTTPException(status_code=400, detail="Поддерживаются только CSV и Excel файлы")

    try:
        # Читаем содержимое файла в BytesIO
        contents = await file.read()
        file_bytes = BytesIO(contents)

        # Обрабатываем CSV
        if file.filename.endswith('.csv'):
            df = pd.read_csv(file_bytes)
        # Обрабатываем Excel
        elif file.filename.endswith(('.xlsx', '.xls')):
            df = pd.read_excel(file_bytes)

        # Пример обработки данных
        result = {
            "filename": file.filename,
            "columns": df.columns.tolist(),
            "shape": df.shape,
            "head": df.head().to_dict(orient='records'),
            "stats": df.describe().to_dict()
        }
        print(df)
        feed = generate_property_feeds(df)
        await file.close()
        return JSONResponse(
            content={
                "status": "success",
                "platform": 'cian',
                "xml": feed
            },
            headers={"Content-Disposition": f"attachment; filename=cian_feed.xml"}
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка обработки файла: {str(e)}")




def generate_property_feeds(df, output_format='all'):
    """
    Генерирует фиды недвижимости из Excel/CSV файла

    Параметры:
        input_file (str): Путь к файлу шаблона (Excel или CSV)
        output_format (str): 'avito', 'cian', 'yandex', 'domclick' или 'all'

    Возвращает:
        Словарь с XML-строками для каждой площадки
    """

    # Результаты
    feeds = ''

    # Общие настройки
    now = datetime.now().strftime('%Y-%m-%d %H:%M')

    cian = ET.Element('feed', xmlns='http://webmaster.yandex.ru/schemas/feed/realty/2010-06')
    ET.SubElement(cian, 'generation-date').text = now

    for _, row in df.iterrows():
        offer = ET.SubElement(cian, 'offer', internal_id=str(row['id']))

        # Базовые поля
        ET.SubElement(offer, 'type').text = 'продажа' if row['category'] == 'продажа' else 'аренда'
        ET.SubElement(offer, 'property-type').text = row['type']
        ET.SubElement(offer, 'description').text = row['description']

        # Адрес
        location = ET.SubElement(offer, 'location')
        ET.SubElement(location, 'address').text = row['address']

        # Цена
        price = ET.SubElement(offer, 'price')
        ET.SubElement(price, 'value').text = str(row['price'])
        ET.SubElement(price, 'currency').text = 'RUR'

        feeds = ET.tostring(cian, encoding='unicode', method='xml')

    return feeds