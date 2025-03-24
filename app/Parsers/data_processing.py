import os
import re

import tkinter as tk
from datetime import datetime
from tkinter import filedialog

import numpy as np
import pandas as pd
from sklearn.impute import KNNImputer


class DataSynchronizer:
    def __init__(self, folder_path, export_type, start_time, end_time, time_step):
        self.folder_path = folder_path
        self.export_type = export_type
        self.start_time = start_time
        self.end_time = end_time
        self.time_step = time_step
        self.df = None
        self.synchronized_df = None

    def read_data_files(self):
        xlsx_files = [
            os.path.join(self.folder_path, f)
            for f in os.listdir(self.folder_path)
            if f.endswith('.xlsx') or f.endswith('.XLSX') and not f.startswith('~$')
        ]

        df_list = []
        for file_path in xlsx_files:
            try:
                # Чтение с обработкой ошибок типов данных
                temp_df = pd.read_excel(
                    file_path,
                    header=0,
                    dtype=str,
                    na_filter=False,
                    engine='openpyxl'
                )

                # Принудительное преобразование названий столбцов в строки
                temp_df.columns = [str(col) for col in temp_df.columns]
                temp_df.columns = [self.clean_column_name(col) for col in temp_df.columns]

                # Удаление полностью пустых строк/столбцов
                temp_df.replace('', np.nan, inplace=True)
                temp_df = temp_df.dropna(how='all').dropna(axis=1, how='all')

                if not temp_df.empty:
                    df_list.append(temp_df)
                    print(f"Файл {os.path.basename(file_path)}: {temp_df.shape}")
                else:
                    print(f"Файл {os.path.basename(file_path)} пропущен (пуст)")

            except Exception as e:
                print(f"Критическая ошибка чтения {file_path}: {str(e)}")
                continue

        if df_list:
            self.df = pd.concat(df_list, axis=0, ignore_index=True)
            print(f"Объединенный DataFrame: {self.df.shape}")
            print("Пример данных:\n", self.df.iloc[:2, :5])
        else:
            print("Все файлы пусты")
            self.df = pd.DataFrame()

    @staticmethod
    def clean_column_name(name):
        """Очистка и стандартизация названий столбцов"""
        if name is None:
            return "unknown"

        # Удаление специальных символов и лишних пробелов
        name = re.sub(r'[^\w\s]', '', str(name).strip())
        name = re.sub(r'\s+', ' ', name)
        return name.lower().replace(' ', '_')

    def process_data(self):
        # Проверяем что данные были успешно загружены
        if self.df is None or self.df.empty:
            print("Ошибка: Нет данных для обработки")
            self.synchronized_df = pd.DataFrame()
            return

        # Обработка данных в соответствии с типом выгрузки
        if self.export_type == '1':
            self.process_type1()
        elif self.export_type == '2':
            self.process_type2()
        elif self.export_type == '3':
            self.process_type3()
        elif self.export_type == '4':
            self.process_type4()
        else:
            print("Неверный тип выгрузки данных.")
            self.df = pd.DataFrame()
        # Вызываем метод заполнения пропущенных значений
        self.fill_missing_values()

    def process_type1(self):
        # Логика обработки для типа 1 (Тип Приморская ТЭЦ)
        if self.df is None or self.df.empty:
            print("Нет данных для обработки.")
            return

        # Создаем временной ряд на основе пользовательского ввода
        time_range = pd.date_range(start=self.start_time, end=self.end_time, freq=self.time_step)
        self.synchronized_df = pd.DataFrame(index=time_range)
        self.synchronized_df.index.name = 'time'  # Устанавливаем имя индекса для последующего соединения

        # Проходим по каждой паре столбцов (предполагаем, что это столбцы Time и ValueY)
        for i in range(0, len(self.df.columns), 2):
            time_col = self.df.columns[i]
            value_col = self.df.columns[i + 1] if i + 1 < len(self.df.columns) else None

            if value_col is None:
                print(f"Нет соответствующего столбца значений для {time_col}. Пропускаем.")
                continue

            try:
                temp_df = pd.DataFrame({
                    'time': pd.to_datetime(self.df[time_col], format='%d.%m.%Y %H:%M', errors='coerce'),
                    'value': pd.to_numeric(self.df[value_col], errors='coerce')
                }).dropna(subset=['time'])
            except Exception as e:
                print(f"Ошибка при обработке столбцов {time_col} и {value_col}: {e}")
                continue

            # Сортируем по времени
            temp_df = temp_df.sort_values('time')

            # Округляем временные метки до ближайшего временного шага
            temp_df['time'] = temp_df['time'].dt.round(self.time_step)

            # Удаляем дубликаты после округления
            temp_df = temp_df.drop_duplicates(subset='time', keep='first')

            # Выполняем объединение с использованием merge_asof
            merged_df = pd.merge_asof(
                self.synchronized_df.reset_index(),
                temp_df,
                on='time',
                direction='nearest',
                tolerance=pd.Timedelta(self.time_step)
            ).set_index('time')

            self.synchronized_df[value_col] = merged_df['value']

            print(f"Обработан столбец '{value_col}'.")

        # После обработки всех столбцов удаляем дубликаты столбцов, если они появились
        self.synchronized_df = self.synchronized_df.loc[~self.synchronized_df.index.duplicated(keep='first')]

    def process_type2(self):
        if self.df is None or self.df.empty:
            print("Ошибка: Нет данных для обработки")
            return

        try:
            # Создаем временной ряд
            time_range = pd.date_range(start=self.start_time, end=self.end_time, freq=self.time_step)
            self.synchronized_df = pd.DataFrame(index=time_range)
            self.synchronized_df.index.name = 'time'

            # Первый столбец - время
            time_series = pd.to_datetime(self.df.iloc[:, 0], errors='coerce')

            # Обрабатываем триплеты с проверкой на пустые столбцы
            for i in range(1, len(self.df.columns), 3):
                try:
                    value_col = self.df.columns[i]
                    quality_col = self.df.columns[i + 1] if i + 1 < len(self.df.columns) else None
                    unit_col = self.df.columns[i + 2] if i + 2 < len(self.df.columns) else None

                    # Проверка пустых столбцов
                    if unit_col is None or self.df[unit_col].isnull().all():
                        units = "н/д"
                        print(f"Предупреждение: Пустой столбец единиц для параметра {value_col}")
                    else:
                        units = self.df[unit_col].iloc[0] if not self.df[unit_col].empty else "н/д"

                    # Обработка качества
                    quality_values = []
                    if quality_col and not self.df[quality_col].isnull().all():
                        quality_values = self.df[quality_col].dropna().unique().tolist()

                    # Формируем название параметра
                    base_name = value_col.split('_значение')[0].strip()
                    param_name = base_name

                    if units and units != "н/д":
                        param_name += f" [{units}]"

                    if quality_values:
                        param_name += f" {{{','.join(map(str, quality_values))}}}"

                    # Обрабатываем значения
                    temp_df = pd.DataFrame({
                        'time': time_series,
                        'value': pd.to_numeric(self.df[value_col], errors='coerce')
                    }).dropna(subset=['time', 'value'])

                    if temp_df.empty:
                        print(f"Пропуск параметра {base_name} - нет данных")
                        continue

                    # Объединение данных
                    merged_df = pd.merge_asof(
                        self.synchronized_df.reset_index().sort_values('time'),
                        temp_df.sort_values('time'),
                        on='time',
                        direction='nearest'
                    )

                    self.synchronized_df[param_name] = merged_df['value'].values

                except Exception as e:
                    print(f"Ошибка обработки триплета {value_col}: {str(e)}")
                    continue

            # Фильтрация полностью пустых столбцов
            self.synchronized_df = self.synchronized_df.dropna(how='all', axis=1)

        except Exception as e:
            print(f"Критическая ошибка: {str(e)}")
            self.synchronized_df = pd.DataFrame()

    def process_type3(self):
        """Универсальный тип обработки данных"""
        if self.df is None or self.df.empty:
            print("Ошибка: Нет данных для обработки")
            self.synchronized_df = pd.DataFrame()
            return

        try:
            # Очистка и стандартизация названий столбцов
            self.df.columns = [self.clean_column_name(col) for col in self.df.columns]

            # Обработка первого столбца как даты и времени
            if len(self.df.columns) < 1:
                print("Ошибка: Отсутствует столбец даты и времени.")
                return

            date_time_col = self.df.columns[0]
            # Попытка преобразовать столбец в datetime
            self.df[date_time_col] = pd.to_datetime(self.df[date_time_col], errors='coerce')

            # Удалить строки с непреобразованными датами
            self.df = self.df.dropna(subset=[date_time_col])

            # Проверить, если у нас есть более одного столбца
            if len(self.df.columns) < 2:
                print("Предупреждение: Нет данных для обработки.")
                self.synchronized_df = self.df[[date_time_col]]
                return

            # Установка индекса по дате и времени
            self.df.set_index(date_time_col, inplace=True)

            # Обработка числовых столбцов
            # Убедитесь, что всеcli_datatyped определены как числовые
            for col in self.df.columns:
                if not pd.api.types.is_numeric_dtype(self.df[col]):
                    try:
                        # Попытка преобразовать столбец в числа
                        self.df[col] = pd.to_numeric(self.df[col], errors='coerce')
                    except:
                        pass  # Если не удалось, оставляем как есть

            # Проверить, есть ли числовые данные
            numeric_columns = [col for col in self.df.columns if pd.api.types.is_numeric_dtype(self.df[col])]

            if not numeric_columns:
                print("Ошибка: Нет числовых столбцов для обработки.")
                self.synchronized_df = pd.DataFrame()
                return

            # Замена всех нечисловых значений на 0
            self.df[numeric_columns] = self.df[numeric_columns].fillna(0)

            # Добавить обработанные данные в synchronized_df
            self.synchronized_df = self.df.copy()

            # Извлечение уникальных временных меток в заданном диапазоне
            start_datetime = pd.to_datetime(self.start_time)
            end_datetime = pd.to_datetime(self.end_time)
            time_range = pd.date_range(start_datetime, end_datetime, freq=self.time_step)

            # Пересечение с existing timestamps
            common_indices = self.synchronized_df.index.intersection(time_range)
            if not common_indices.empty:
                self.synchronized_df = self.synchronized_df.loc[common_indices].sort_index()
            else:
                print("Предупреждение: Нет данных в заданном временном диапазоне.")
                self.synchronized_df = pd.DataFrame()

        except Exception as e:
            print(f"Ошибка при обработке универсального типа: {str(e)}")
            self.synchronized_df = pd.DataFrame()

    def process_type4(self):
        # Заглушка для обработки типа 4
        print("Обработка данных для Типа 4 пока не реализована.")
        self.synchronized_df = self.df

    def fill_missing_values(self):
        if self.synchronized_df is None or self.synchronized_df.empty:
            print("Нет данных для заполнения пропусков")
            return

        # Выбираем только числовые столбцы
        numeric_cols = self.synchronized_df.select_dtypes(include=[np.number]).columns

        if not numeric_cols.empty:
            print("Заполнение пропусков...")
            imputer = KNNImputer(n_neighbors=5)
            self.synchronized_df[numeric_cols] = imputer.fit_transform(self.synchronized_df[numeric_cols])
        else:
            print("Нет числовых столбцов для заполнения пропусков")


class SummaryTableGenerator:
    def __init__(self, synchronized_df):
        self.synchronized_df = synchronized_df
        self.summary_df = None

    def generate_summary_table(self):
        if self.synchronized_df.empty:
            print("Нет данных для генерации сводной таблицы")
            self.summary_df = pd.DataFrame()
            return
        summary_data = []
        for col in self.synchronized_df.columns:
            try:
                # Принудительное преобразование названия в строку
                col_str = str(col)
                col_data = self.synchronized_df[col].apply(pd.to_numeric, errors='coerce').dropna()

                # Пропуск нечисловых столбцов
                if col_data.empty:
                    continue

                avg_value = col_data.mean()
                max_value = col_data.max()
                min_value = col_data.min()
                percent_deviation = ((max_value / min_value - 1) * 100) if min_value != 0 else None
                start_value = col_data.iloc[0]
                end_value = col_data.iloc[-1]
                measurement_type = self.determine_measurement_type(col)

                summary_data.append({
                    'Параметр': col_str,
                    'Среднее': avg_value,
                    'Max': max_value,
                    'Min': min_value,
                    '% отклонения': percent_deviation,
                    'Начальное значение': start_value,
                    'Конечное значение': end_value,
                    'Тип параметра': measurement_type
                })
            except Exception as e:
                print(f"Ошибка обработки столбца {col}: {str(e)}")
                continue

        self.summary_df = pd.DataFrame(summary_data)

    @staticmethod
    def determine_measurement_type(parameter_name):
        measurement_types = {
            'Температура': ['температура', 't ', ' t', 'temp', 'temperature'],
            'Давление': ['давление', 'p ', ' p', 'pressure'],
            'Расход': ['расход', 'flow'],
            'Уровень': ['уровень', 'level'],
            'Мощность': ['мощность', 'power'],
            # Добавьте дополнительные типы при необходимости
        }

        for m_type, keywords in measurement_types.items():
            for keyword in keywords:
                if keyword.lower() in parameter_name.lower():
                    return m_type

        return 'Неизвестно'


class PlotGenerator:
    def __init__(self, synchronized_df, summary_df, save_path):
        self.synchronized_df = synchronized_df
        self.summary_df = summary_df
        self.save_path = save_path

    def generate_plots(self):
        print("Генерация интерактивного графика...")
        import plotly.graph_objs as go
        if self.synchronized_df.empty or self.summary_df.empty:
            print("Нет данных для построения графиков")
            return

        try:
            # Очистка и подготовка данных
            self.synchronized_df.columns = self.synchronized_df.columns.str.strip()
            self.summary_df['Параметр'] = self.summary_df['Параметр'].str.strip()

            # Создание основного графика
            data = []
            for col in self.synchronized_df.columns:
                stats = self.summary_df[self.summary_df['Параметр'] == col]
                if stats.empty:
                    continue

                stats = stats.iloc[0]

                # Основной график параметра
                trace = go.Scatter(
                    x=self.synchronized_df.index,
                    y=self.synchronized_df[col],
                    name=col,
                    mode='lines',
                    hovertemplate=(
                        f'<b>{col}</b><br>'
                        'Время: %{x}<br>'
                        'Значение: %{y}<extra></extra>'
                    )
                )
                data.append(trace)

                # Создание невидимых следов для статистики
                for stat_type in ['Среднее', 'Max', 'Min']:
                    data.append(go.Scatter(
                        x=self.synchronized_df.index,
                        y=[stats[stat_type]] * len(self.synchronized_df),
                        name=f'{col} {stat_type}',
                        visible=False,
                        line=dict(dash='dash'),
                        hoverinfo='none'
                    ))

            # Создание кнопок управления
            buttons = [
                dict(
                    label="📈 Только графики",
                    method="update",
                    args=[{"visible": [True] * len(self.synchronized_df.columns) + [False] * (
                            3 * len(self.synchronized_df.columns))}]
                ),
                dict(
                    label="📊 Показать статистику",
                    method="update",
                    args=[{"visible": [True] * (4 * len(self.synchronized_df.columns))}]
                )
            ]

            layout = go.Layout(
                title='Интерактивный график параметров',
                xaxis=dict(title='Время'),
                yaxis=dict(title='Значение'),
                legend=dict(title='Параметры'),
                hovermode='x unified',
                updatemenus=[dict(
                    type="buttons",
                    direction="right",
                    x=1.0,
                    xanchor="right",
                    y=1.1,
                    buttons=buttons
                )]
            )

            fig = go.Figure(data=data, layout=layout)

            # Настройка легенды
            fig.update_layout(
                legend=dict(
                    itemclick='toggle',
                    itemdoubleclick='toggleothers'
                )
            )

            # Сохранение графика
            fig.write_html(self.save_path)
            print("График успешно сохранен")

        except Exception as e:
            print(f"Ошибка генерации графиков: {str(e)}")


class Application:
    def __init__(self):
        self.folder_path = ''
        self.export_type = ''
        self.start_time = None
        self.end_time = None
        self.time_step = ''
        self.output_format = ''
        self.save_path = ''
        self.data_synchronizer = None
        self.summary_generator = None

    def run(self):
        self.select_data_folder()
        self.select_export_type()
        self.input_time_interval()
        self.input_time_step()

        self.data_synchronizer = DataSynchronizer(
            self.folder_path, self.export_type, self.start_time, self.end_time, self.time_step
        )

        self.data_synchronizer.read_data_files()
        self.data_synchronizer.process_data()

        # Заполняем пропущенные значения
        self.data_synchronizer.fill_missing_values()

        if self.data_synchronizer.synchronized_df is not None and not self.data_synchronizer.synchronized_df.empty:
            self.summary_generator = SummaryTableGenerator(self.data_synchronizer.synchronized_df)
            self.summary_generator.generate_summary_table()

            # Вывод размера данных
            print(f"Размер synchronized_df: {self.data_synchronizer.synchronized_df.shape}")
            print(f"Размер summary_df: {self.summary_generator.summary_df.shape}")

            self.choose_output_format()
            self.choose_save_location()
            self.save_output()
            print("Обработка завершена успешно.")
        else:
            print("Синхронизация данных не выполнена или нет данных для сохранения.")

    def select_data_folder(self):
        root = tk.Tk()
        root.withdraw()
        self.folder_path = filedialog.askdirectory(title='Выберите папку с данными')
        if not self.folder_path:
            print("Папка не выбрана. Завершение работы.")
            exit()
        print(f"Выбранная папка: {self.folder_path}")

    def select_export_type(self):
        print("Выберите тип выгрузки данных:")
        print("1 - Тип Приморская ТЭЦ")
        print("2 - Тип 2")
        print("3 - Тип 3")
        print("4 - Тип 4")

        export_type = input("Введите номер, соответствующий типу выгрузки: ")
        if export_type in ['1', '2', '3', '4']:
            self.export_type = export_type
        else:
            print("Неверный тип выгрузки данных. Завершение работы.")
            exit()

    def input_time_interval(self):
        start_time_str = input("Введите начальное время (например, '23.10.2024 09:00'): ")
        end_time_str = input("Введите конечное время (например, '23.10.2024 16:00'): ")

        try:
            self.start_time = datetime.strptime(start_time_str, '%d.%m.%Y %H:%M')
            self.end_time = datetime.strptime(end_time_str, '%d.%m.%Y %H:%M')
        except ValueError:
            print("Неверный формат даты и времени. Завершение работы.")
            exit()

    def input_time_step(self):
        time_step = input("Введите временной шаг синхронизации (например, '1min', '5min', '1H'): ")
        # Проверяем корректность временного шага
        try:
            pd.date_range(start=self.start_time, end=self.end_time, freq=time_step)
            self.time_step = time_step
        except ValueError as e:
            print(f"Неверный временной шаг: {e}. Завершение работы.")
            exit()

    def choose_output_format(self):
        print("Выберите формат сохранения:")
        print("1 - Excel")
        print("2 - CSV")
        print("3 - HTML (интерактивные графики)")

        output_format = input("Введите номер, соответствующий формату сохранения: ")

        format_mapping = {'1': 'excel', '2': 'csv', '3': 'html'}

        if output_format in format_mapping:
            self.output_format = format_mapping[output_format]
        else:
            print("Неверный формат сохранения. Завершение работы.")
            exit()

    def choose_save_location(self):
        root = tk.Tk()
        root.withdraw()
        extensions = {'excel': '.xlsx', 'csv': '.csv', 'html': '.html'}
        save_extension = extensions.get(self.output_format, '.csv')

        self.save_path = filedialog.asksaveasfilename(title='Сохранить файл как', defaultextension=save_extension)
        if not self.save_path:
            print("Место сохранения не выбрано. Завершение работы.")
            exit()
        print(f"Файл будет сохранен как: {self.save_path}")

    def save_output(self):
        if self.output_format == 'excel':
            self.save_to_excel()
        elif self.output_format == 'csv':
            self.save_to_csv()
        elif self.output_format == 'html':
            self.save_to_html()

    def save_to_excel(self):
        print("Начало сохранения в Excel...")
        with pd.ExcelWriter(self.save_path) as writer:
            print("Сохранение синхронизированных данных на Лист1...")
            self.data_synchronizer.synchronized_df.to_excel(writer, sheet_name='Лист1')
            print("Сохранение сводной таблицы на Лист2...")
            if self.summary_generator.summary_df is not None:
                self.summary_generator.summary_df.to_excel(writer, sheet_name='Лист2', index=False)
        print("Данные успешно сохранены в Excel файл.")

    def save_to_csv(self):
        self.data_synchronizer.synchronized_df.to_csv(self.save_path, encoding='utf-8')
        summary_path = os.path.splitext(self.save_path)[0] + '_summary.csv'
        if self.summary_generator.summary_df is not None:
            self.summary_generator.summary_df.to_csv(summary_path, index=False, encoding='utf-8')
        print("Данные сохранены в CSV файлы.")

    def save_to_html(self):
        print("Начало генерации интерактивных графиков...")
        plot_generator = PlotGenerator(self.data_synchronizer.synchronized_df, self.summary_generator.summary_df,
                                       self.save_path)
        plot_generator.generate_plots()
        print("Интерактивные графики успешно сохранены в HTML файл.")


if __name__ == "__main__":
    app = Application()
    app.run()
