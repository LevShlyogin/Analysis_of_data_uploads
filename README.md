# Data Analysis Web-app

This web application provides a simple interface for processing, synchronizing, and visualizing time series data from multiple files. It allows users to upload files, specify time parameters, and export the processed data in various formats.

## Features

- Upload multiple data files for processing
- Select specific export types and time parameters
- Synchronize data with custom time steps
- Generate summary tables from the processed data
- Create visualizations and plots
- Export results in Excel, CSV, or HTML formats
- User-friendly web interface

## Project Structure

```
/project/
├── app/
│   └── Parsers/
│       ├── data_processing.py
│       └── parser.py
├── static/
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── script.js
├── templates/
│   ├── index.html
│   └── error.html
├── main.py
├── requirements.txt
├── Dockerfile
└── docker-compose.yml
```

## Installation

### Using Docker

1. Make sure you have Docker and Docker Compose installed
2. Clone this repository
3. Navigate to the project directory
4. Run the application using Docker Compose:

```bash
docker-compose up
```

### Manual Installation

1. Clone this repository
2. Create a virtual environment:

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install the requirements:

```bash
pip install -r requirements.txt
```

4. Run the application:

```bash
uvicorn main:app --reload
```

## Usage

1. Open your web browser and navigate to `http://localhost:8000`
2. Upload your data files using the form
3. Specify the parameters:
   - Export type
   - Start time
   - End time
   - Time step
   - Output format (Excel, CSV, or HTML)
4. Click "Process" to start the data processing
5. Download or view the results

## Core Components

### DataSynchronizer

Reads and processes data files, synchronizing them according to specified time parameters.

### SummaryTableGenerator

Creates summary tables from the synchronized data for easier analysis.

### PlotGenerator

Generates visual representations of the processed data when HTML output format is selected.

## Requirements

The main dependencies for this project are:

- FastAPI
- Pandas
- Jinja2
- Python 3.12

For a complete list of dependencies, see `requirements.txt`