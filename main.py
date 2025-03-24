from fastapi import FastAPI, UploadFile, File, Form, BackgroundTasks
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.requests import Request
from fastapi.staticfiles import StaticFiles
import shutil
import tempfile
from typing import List
from datetime import datetime
import os
import pandas as pd

# Импортируем ваши классы
from app.Parsers.data_processing import DataSynchronizer, SummaryTableGenerator, PlotGenerator

app = FastAPI()
# Указываем директорию с шаблонами
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

# Настраиваем обслуживание статических файлов
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")

def cleanup_dirs(dirs):
    for dir_path in dirs:
        if os.path.exists(dir_path):
            shutil.rmtree(dir_path)

@app.get("/", response_class=HTMLResponse)
async def main(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/process/")
async def process_data(
    request: Request,
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    export_type: str = Form(...),
    start_time: str = Form(...),
    end_time: str = Form(...),
    time_step: str = Form(...),
    output_format: str = Form(...),
):
    # Проверка типа выгрузки
    if export_type not in {'1', '2', '3', '4', '5'}:
        return templates.TemplateResponse("error.html",
                                          {"request": request,
                                           "message": "Недопустимый тип выгрузки."})

    # Проверка корректности шага синхронизации
    allowed_steps = {'1S', '1min', '5min', '15min', '30min', '1H', '1D'}
    if time_step not in allowed_steps:
        return templates.TemplateResponse("error.html", {"request": request, "message": "Недопустимый временной шаг."})

    # Создаем временные директории для текущего запроса
    temp_dir = tempfile.mkdtemp()
    output_dir = tempfile.mkdtemp()

    try:
        # Сохраняем загруженные файлы в temp_dir
        for file in files:
            contents = await file.read()
            file_path = os.path.join(temp_dir, file.filename)
            with open(file_path, 'wb') as f:
                f.write(contents)

        # Преобразуем строки в datetime (формат для datetime-local: 'YYYY-MM-DDTHH:MM')
        start_datetime = datetime.strptime(start_time, '%Y-%m-%dT%H:%M')
        end_datetime = datetime.strptime(end_time, '%Y-%m-%dT%H:%M')

        # Создаем экземпляр DataSynchronizer
        data_synchronizer = DataSynchronizer(
            folder_path=temp_dir,
            export_type=export_type,
            start_time=start_datetime,
            end_time=end_datetime,
            time_step=time_step,
        )

        data_synchronizer.read_data_files()
        data_synchronizer.process_data()

        # Генерируем сводную таблицу
        summary_generator = SummaryTableGenerator(data_synchronizer.synchronized_df)
        summary_generator.generate_summary_table()

        # Сохраняем результаты
        if output_format == 'excel':
            output_file_path = os.path.join(output_dir, "result.xlsx")
            with pd.ExcelWriter(output_file_path) as writer:
                data_synchronizer.synchronized_df.to_excel(writer, sheet_name='Лист1')
                summary_generator.summary_df.to_excel(writer, sheet_name='Лист2', index=False)
            background_tasks.add_task(cleanup_dirs, [temp_dir, output_dir])
            return FileResponse(output_file_path, filename="result.xlsx", background=background_tasks)
        elif output_format == 'csv':
            output_file_path = os.path.join(output_dir, "result.csv")
            data_synchronizer.synchronized_df.to_csv(output_file_path, encoding='utf-8')
            background_tasks.add_task(cleanup_dirs, [temp_dir, output_dir])
            return FileResponse(output_file_path, filename="result.csv", background=background_tasks)
        elif output_format == 'html':
            output_file_path = os.path.join(output_dir, "result.html")
            plot_generator = PlotGenerator(
                data_synchronizer.synchronized_df,
                summary_generator.summary_df,
                output_file_path
            )
            plot_generator.generate_plots()
            with open(output_file_path, 'r', encoding='utf-8') as f:
                html_content = f.read()
            # Не удаляем директории сразу, так как HTML контент уже загружен в память
            background_tasks.add_task(cleanup_dirs, [temp_dir, output_dir])
            return HTMLResponse(content=html_content)
        else:
            return templates.TemplateResponse("error.html",
                                              {"request": request, "message": "Неверный формат сохранения."})
    except Exception as e:
        # Обработка исключений и отображение ошибки пользователю
        return templates.TemplateResponse("error.html", {"request": request, "message": str(e)})