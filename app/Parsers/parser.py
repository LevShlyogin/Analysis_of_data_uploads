import pandas as pd
from datetime import datetime, timedelta

# Чтение исходного файла
df = pd.read_excel("C:/Users/lrshlyogin/PycharmProjects/FastApiTest/app/Data_3.xlsx", header=0)

# Создаем временной ряд с интервалом в 1 минуту
start_time = datetime.strptime('23.10.2024 9:00', '%d.%m.%Y %H:%M')
end_time = start_time + timedelta(hours=7)
time_range = pd.date_range(start=start_time, end=end_time, freq='1min')

# Создаем новый DataFrame для синхронизированных данных с индексом по времени
synchronized_df = pd.DataFrame(index=time_range)

# Проходим по каждой паре столбцов (Time и ValueY)
for i in range(0, len(df.columns), 2):
    time_col = df.columns[i]        # Столбец с временными метками
    value_col = df.columns[i + 1]   # Столбец с значениями параметра

    # Преобразуем время в datetime, игнорируя ошибки, если есть некорректные значения
    try:
        temp_df = pd.DataFrame({
            'time': pd.to_datetime(df[time_col], format='%d.%m.%Y %H:%M', errors='coerce'),
            'value': df[value_col]
        })
    except Exception as e:
        print(f"Ошибка при обработке столбца {time_col}: {e}")
        continue

    # Удаляем строки с некорректным временем
    temp_df = temp_df.dropna(subset=['time'])

    # Округляем временные метки до ближайшей минуты
    temp_df['time'] = temp_df['time'].dt.round('min')

    # Удаляем дубликаты временных меток после округления
    temp_df = temp_df.drop_duplicates(subset='time', keep='first')

    # Устанавливаем время как индекс
    temp_df.set_index('time', inplace=True)

    # Проверка на наличие данных
    if temp_df['value'].isnull().all():
        print(f"Все значения для '{value_col}' отсутствуют. Столбец пропущен.")
        continue

    # Ресемплируем данные с интервалом в 1 минуту и интерполируем пропущенные значения
    resampled = temp_df.resample('1min').interpolate(method='linear')

    # Синхронизация с основным временным рядом
    resampled = resampled.reindex(synchronized_df.index, method='nearest')

    # Добавляем в синхронизированный DataFrame, используя название параметра как имя столбца
    synchronized_df[value_col] = resampled['value']

    # Отладочный вывод для проверки данных столбца
    print(f"Обработан столбец '{value_col}':")
    print(synchronized_df[value_col].head())

# Сохраняем результат в CSV
synchronized_df.to_csv('synchronized_data.csv', encoding="utf-8")

print("Синхронизация завершена.")