import pandas as pd
import os
import glob
import re
from datetime import datetime

# Настройка для подавления предупреждений
pd.set_option('future.no_silent_downcasting', True)

# Глобальный словарь для хранения связи "КОД -> ПОЛНОЕ ОПИСАНИЕ"
GLOBAL_CODE_MAP = {}


def clean_parameter_name(raw_name):
    """
    Возвращает красивое полное имя для итоговой Excel.
    """
    if not isinstance(raw_name, str):
        return str(raw_name)

    match = re.match(r'^(\[\d+\]\s*)([A-Z0-9_]+)', raw_name)
    if match:
        full_prefix = match.group(1)
        code = match.group(2)
        start_pos = len(full_prefix) + len(code)
        second_occurrence = raw_name.find(code, start_pos)

        if second_occurrence != -1:
            cleaned = raw_name[:second_occurrence].rstrip(' ,')
            return cleaned

    return raw_name.strip()


def extract_parameter_code(raw_name):
    """
    Вытаскивает только уникальный КОД параметра.
    """
    if not isinstance(raw_name, str):
        return str(raw_name)

    match = re.match(r'^\[\d+\]\s*([A-Z0-9_]+)', raw_name)
    if match:
        return match.group(1)

    return raw_name.strip()


def parse_date_column(series):
    """Распознает и числа Excel, и строки."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    first_val = series.iloc[0]
    is_numeric = False
    try:
        float(first_val)
        is_numeric = True
    except (ValueError, TypeError):
        is_numeric = False

    if is_numeric:
        return pd.to_datetime(series, unit='D', origin='1899-12-30')
    else:
        return pd.to_datetime(series, dayfirst=True)


def process_single_file_content(file_path, interval_str):
    """
    Читает файл, выравнивает его по сетке времени, переименовывает столбцы в КОДЫ.
    """
    filename = os.path.basename(file_path)
    print(f"Чтение и первичная обработка: {filename}...")

    try:
        # 1. Читаем метаданные
        df_raw = pd.read_excel(file_path, header=None)

        start_row = 7
        header_row = None

        # Пытаемся найти начало данных
        for i in range(start_row, len(df_raw)):
            val = str(df_raw.iloc[i, 0])
            if val == 'nan' or not val.strip():
                header_row = i + 1
                break

            code = extract_parameter_code(val)
            full_name = clean_parameter_name(val)

            key_id_match = re.match(r'^(\[\d+\])', val)
            if key_id_match:
                GLOBAL_CODE_MAP[code] = full_name

        if header_row is None:
            # Если это уже обработанный файл (там нет метаданных в строках 7+), мы его пропускаем
            print(f"  Пропуск: Не найдена структура исходных данных (возможно, это готовый отчет).")
            return None

        # 2. Читаем данные
        df = pd.read_excel(file_path, header=header_row)
        df.rename(columns={df.columns[0]: 'Date'}, inplace=True)

        # 3. Обработка времени
        df['Date'] = parse_date_column(df['Date'])
        df.set_index('Date', inplace=True)
        df.sort_index(inplace=True)
        df = df[~df.index.duplicated(keep='first')]

        # 4. Переименование столбцов в КОДЫ
        new_columns = {}
        for col in df.columns:
            col_str = str(col)
            match = re.match(r'^(\[\d+\])', col_str)
            if match:
                code = extract_parameter_code(col_str)
                new_columns[col] = code
                if code not in GLOBAL_CODE_MAP:
                    GLOBAL_CODE_MAP[code] = clean_parameter_name(col_str)
            else:
                new_columns[col] = col_str

        df.rename(columns=new_columns, inplace=True)

        # 5. ЛОКАЛЬНОЕ ЗАПОЛНЕНИЕ (Внутри файла)
        df = df.infer_objects(copy=False)
        df = df.ffill().bfill()

        # 6. Ресемплинг на сетку (локально)
        if not df.empty:
            start = df.index.min().floor(interval_str)
            end = df.index.max().ceil(interval_str)
            grid = pd.date_range(start, end, freq=interval_str)

            df = df.reindex(grid, method='ffill')
            df.index.name = 'Date'

        return df

    except Exception as e:
        print(f"Ошибка при чтении {filename}: {e}")
        return None


def main_process(folder_path, merge_all, interval_str):
    files = glob.glob(os.path.join(folder_path, "*.xls*"))

    # ИСПРАВЛЕНИЕ: Убрана проверка на " - " в имени файла.
    # Теперь игнорируем только файлы, начинающиеся с "_" или "~$"
    files = [f for f in files if not (os.path.basename(f).startswith("_") or os.path.basename(f).startswith("~$"))]

    if not files:
        print("Excel файлы не найдены.")
        return

    print(f"Найдено файлов: {len(files)}")

    processed_dfs = []

    # --- ЭТАП 1: Обработка файлов ---
    for file_path in files:
        df = process_single_file_content(file_path, interval_str)
        if df is not None:
            df.dropna(axis=1, how='all', inplace=True)

            if merge_all:
                processed_dfs.append(df)
            else:
                final_rename = {code: name for code, name in GLOBAL_CODE_MAP.items()}
                df.rename(columns=final_rename, inplace=True)

                out_name = "_" + os.path.basename(file_path)
                df.reset_index().to_excel(os.path.join(folder_path, out_name), index=False)
                print(f"Сохранено: {out_name}")
                GLOBAL_CODE_MAP.clear()

    # --- ЭТАП 2: Объединение ---
    if merge_all and processed_dfs:
        print("\nНачинаю объединение файлов...")

        full_df = pd.concat(processed_dfs, axis=0)
        full_df = full_df.groupby(full_df.index).last()
        full_df.sort_index(inplace=True)

        if not full_df.empty:
            print("Формирование единой временной шкалы...")
            global_start = full_df.index.min()
            global_end = full_df.index.max()
            global_grid = pd.date_range(start=global_start, end=global_end, freq=interval_str)

            full_df = full_df.reindex(global_grid)
            full_df.index.name = 'Date'

        full_df.dropna(axis=1, how='all', inplace=True)

        print("Восстановление имен параметров...")
        rename_map = {code: name for code, name in GLOBAL_CODE_MAP.items() if code in full_df.columns}
        full_df.rename(columns=rename_map, inplace=True)

        # Генерация имени
        if not full_df.empty:
            start_dt = full_df.index.min()
            end_dt = full_df.index.max()

            time_fmt = "%d.%m.%Y %H_%M"
            file_name = f"{start_dt.strftime(time_fmt)} - {end_dt.strftime(time_fmt)}.xlsx"
            out_path = os.path.join(folder_path, file_name)

            print(f"Сохранение итогового файла: {file_name} ...")
            full_df.reset_index().to_excel(out_path, index=False)

            print(f"==========================================")
            print(f"УСПЕХ! Файл создан: {out_path}")
            print(f"==========================================")
        else:
            print("Итоговая таблица пуста.")


if __name__ == "__main__":
    target_folder = input("Введите путь к папке с Excel файлами: ").strip().strip('"')

    if os.path.isdir(target_folder):
        merge_input = input("Объединить все файлы в один общий Excel? (yes/no): ").strip().lower()
        should_merge = (merge_input == 'yes' or merge_input == 'y')

        print("\nЗадайте интервал (Enter = 1s). Примеры: 1s, 100ms, 1min")
        interval_input = input("Интервал: ").strip()
        if not interval_input:
            interval_input = '1s'

        main_process(target_folder, should_merge, interval_input)
    else:
        print("Путь не найден.")