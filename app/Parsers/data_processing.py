import os
import pandas as pd
import numpy as np
from datetime import datetime
import tkinter as tk
from tkinter import filedialog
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
            if f.endswith('.xlsx') and not f.startswith('~$')
        ]
        df_list = []
        for file in xlsx_files:
            try:
                temp_df = pd.read_excel(file, header=0)
                if not temp_df.empty and temp_df.dropna(how='all').shape[1] != 0:
                    df_list.append(temp_df)
                else:
                    print(f"Файл {file} пуст или содержит только NaN значения и будет пропущен.")
            except Exception as e:
                print(f"Ошибка при чтении файла {file}: {e}")
        if df_list:
            self.df = pd.concat(df_list, ignore_index=True)
            print("Данные успешно считаны и объединены.")
        else:
            print("Не найдено файлов для обработки или возникли ошибки при чтении файлов.")
            self.df = pd.DataFrame()

    def process_data(self):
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
            print("Нет данных для обработки.")
            return

            # Создаем временной ряд на основе пользовательского ввода
        time_range = pd.date_range(start=self.start_time, end=self.end_time, freq=self.time_step)
        self.synchronized_df = pd.DataFrame(index=time_range)
        self.synchronized_df.index.name = 'time'

        # Получаем уникальные названия параметров без суффиксов
        unique_params = set([col.split()[0] for col in self.df.columns if col.startswith("БЛ-")])

        for param in unique_params:
            # Находим все связанные столбцы для данного параметра
            quality_col = f"{param} \"Качество\""
            units_col = f"{param} \"Единицы\""
            value_col = f"{param} \"Значение\""

            if quality_col in self.df.columns:
                del self.df[quality_col]  # Удаляем столбец "Качество"

            if units_col in self.df.columns and value_col in self.df.columns:
                units = self.df[units_col].iloc[0]  # Предполагаем, что единицы измерения одинаковы для всего столбца
                new_col_name = f"{param} [{units}]"

                # Преобразуем столбец значений в числовой формат
                self.df[value_col] = pd.to_numeric(self.df[value_col], errors='coerce')

                # Переименовываем столбец значений и добавляем его в синхронизированный DataFrame
                self.synchronized_df[new_col_name] = self.df[value_col]

                # Удаляем старые столбцы "Единицы" и "Значение"
                del self.df[units_col]
                del self.df[value_col]

        # Удаляем оставшиеся столбцы "Единицы" и "Качество", если такие есть
        columns_to_drop = [col for col in self.df.columns if
                           col.endswith("\"Единицы\"") or col.endswith("\"Качество\"")]
        self.df.drop(columns=columns_to_drop, inplace=True)

        print("Обработка данных для Типа 2 завершена.")

    def process_type3(self):
        # Заглушка для обработки типа 3
        print("Обработка данных для Типа 3 пока не реализована.")
        self.synchronized_df = self.df

    def process_type4(self):
        # Заглушка для обработки типа 4
        print("Обработка данных для Типа 4 пока не реализована.")
        self.synchronized_df = self.df

    # Метод synchronize_data больше не нужен, т.к. синхронизация происходит внутри process_type1

    def fill_missing_values(self):
        if self.synchronized_df is None or self.synchronized_df.empty:
            print("Нет данных для заполнения пропущенных значений.")
            return

        # Преобразуем все потенциально числовые столбцы в числовой тип данных (float)
        for col in self.synchronized_df.columns:
            self.synchronized_df[col] = pd.to_numeric(self.synchronized_df[col], errors='coerce')

        # Выбираем только числовые столбцы
        numeric_cols = self.synchronized_df.select_dtypes(include=[np.number]).columns.tolist()

        # Определяем столбцы, которые полностью состоят из NaN
        cols_with_all_nan = [col for col in numeric_cols if self.synchronized_df[col].isna().all()]
        cols_to_impute = [col for col in numeric_cols if col not in cols_with_all_nan]

        if not cols_to_impute:
            print("Нет числовых столбцов с данными для заполнения пропущенных значений.")
            return

        # Используем SimpleImputer для предварительного заполнения средними значениями
        from sklearn.impute import SimpleImputer
        simple_imputer = SimpleImputer(strategy='mean')
        self.synchronized_df[cols_to_impute] = simple_imputer.fit_transform(self.synchronized_df[cols_to_impute])

        # Проверяем, остались ли пропуски
        missing_after_simple_imputer = self.synchronized_df[cols_to_impute].isna().sum()
        print("Количество пропусков после SimpleImputer:")
        print(missing_after_simple_imputer)

        # Если после SimpleImputer остались пропуски, применяем KNNImputer
        if self.synchronized_df[cols_to_impute].isna().sum().sum() > 0:
            imputer = KNNImputer(n_neighbors=5)
            self.synchronized_df[cols_to_impute] = imputer.fit_transform(self.synchronized_df[cols_to_impute])

        # Проверка количества пропусков после KNNImputer
        total_missing = self.synchronized_df[cols_to_impute].isna().sum().sum()
        print(f"Общее количество пропусков после импьютации: {total_missing}")


class SummaryTableGenerator:
    def __init__(self, synchronized_df):
        self.synchronized_df = synchronized_df
        self.summary_df = None

    def generate_summary_table(self):
        summary_data = []
        for col in self.synchronized_df.columns:
            col_data = self.synchronized_df[col].dropna()

            if col_data.empty:
                continue

            avg_value = col_data.mean()
            max_value = col_data.max()
            min_value = col_data.min()
            percent_deviation = ((max_value / min_value - 1)* 100) if min_value != 0 else None
            start_value = col_data.iloc[0]
            end_value = col_data.iloc[-1]
            measurement_type = self.determine_measurement_type(col)

            summary_data.append({
                'Параметр': col,
                'Среднее': avg_value,
                'Max': max_value,
                'Min': min_value,
                '% отклонения': percent_deviation,
                'Начальное значение': start_value,
                'Конечное значение': end_value,
                'Тип параметра': measurement_type
            })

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

        # Очистка названий столбцов
        self.synchronized_df.columns = self.synchronized_df.columns.str.strip()
        self.summary_df['Параметр'] = self.summary_df['Параметр'].str.strip()

        # Вывод названий для проверки
        print("Названия столбцов в synchronized_df:")
        print(self.synchronized_df.columns.tolist())

        print("Названия параметров в summary_df:")
        print(self.summary_df['Параметр'].tolist())

        # Создаем список для хранения всех следов (traces)
        data = []
        for col in self.synchronized_df.columns:
            # Ищем соответствующий параметр в summary_df
            stats = self.summary_df[self.summary_df['Параметр'] == col]
            if stats.empty:
                print(f"Предупреждение: Параметр '{col}' не найден в summary_df.")
                continue
            stats = stats.iloc[0]

            avg_value = stats['Среднее']
            max_value = stats['Max']
            min_value = stats['Min']
            percent_deviation = stats['% отклонения']

            # Создаем trace для текущего параметра
            trace = go.Scatter(
                x=self.synchronized_df.index,
                y=self.synchronized_df[col],
                name=col,
                mode='lines',
                hovertemplate=(
                    f'Время: {{x}}<br>'
                    f'{col}: {{y}}<br>'
                    f'Среднее: {avg_value:.2f}<br>'
                    f'Макс: {max_value:.2f}<br>'
                    f'Мин: {min_value:.2f}<br>'
                    f'% отклонения: {percent_deviation:.2f}%<br>'
                    '<extra></extra>'
                )
            )
            data.append(trace)

        # Проверяем, есть ли данные для отображения
        if not data:
            print("Нет данных для отображения на графике.")
            return

        # Создаем layout
        layout = go.Layout(
            title='Интерактивный график параметров',
            xaxis=dict(title='Время'),
            yaxis=dict(title='Значение'),
            legend=dict(title='Параметры'),
            hovermode='x unified'
        )

        fig = go.Figure(data=data, layout=layout)

        # Добавляем возможность скрывать/показывать графики через легенду
        fig.update_layout(
            legend=dict(
                itemclick='toggle',  # Клик для переключения видимости
                itemdoubleclick='toggleothers'  # Двойной клик для отображения только выбранного
            )
        )

        print("Сохранение графика в HTML файл...")
        fig.write_html(self.save_path)

        print("Интерактивный график успешно сохранен в HTML файл.")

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
        plot_generator = PlotGenerator(self.data_synchronizer.synchronized_df, self.summary_generator.summary_df, self.save_path)
        plot_generator.generate_plots()
        print("Интерактивные графики успешно сохранены в HTML файл.")

if __name__ == "__main__":
    app = Application()
    app.run()