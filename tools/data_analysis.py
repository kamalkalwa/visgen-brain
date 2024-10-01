import pandas as pd
import matplotlib.pyplot as plt
from typing import Dict, Any
from tools.base import Base
from utils.logger import logger

class DataAnalysis(Base):
    name = "data_analysis"
    description = "Perform data analysis and visualization tasks"

    def __init__(self):
        super().__init__()
        self.data = None

    async def execute(self, action: str, **kwargs) -> Dict[str, Any]:
        logger.info(f"Performing data analysis action: {action} with kwargs: {kwargs}")
        try:
            action_map = {
                "load": self.load_data,
                "describe": self.describe_data,
                "plot": self.plot_data,
                "filter": self.filter_data
            }

            if action in action_map:
                return await action_map[action](**kwargs)
            else:
                raise ValueError(f"Unknown data analysis action: {action}")
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def load_data(self, **kwargs) -> Dict[str, Any]:
        file_path = kwargs.get('file_path')
        data = pd.read_csv(file_path)  # You can extend this to support other formats
        return {"status": "success", "action": "load", "data": data.to_dict()}

    async def describe_data(self, **kwargs) -> Dict[str, Any]:
        data = kwargs.get('data')
        df = pd.DataFrame(data)
        description = df.describe()
        return {"status": "success", "action": "describe", "description": description.to_dict()}

    async def plot_data(self, **kwargs) -> Dict[str, Any]:
        data = kwargs.get('data')
        df = pd.DataFrame(data)
        column = kwargs.get('column')
        plt.figure(figsize=(10, 6))
        df[column].hist(bins=30)
        plt.title(f'Histogram of {column}')
        plt.xlabel(column)
        plt.ylabel('Frequency')
        plt.grid(False)
        plt.savefig(f"{column}_histogram.png")  # Save the plot as a file
        plt.close()
        return {"status": "success", "action": "plot", "message": f"Plot saved as {column}_histogram.png"}

    async def filter_data(self, **kwargs) -> Dict[str, Any]:
        data = kwargs.get('data')
        df = pd.DataFrame(data)
        condition = kwargs.get('condition')  # Expecting a valid pandas condition
        filtered_data = df.query(condition)
        return {"status": "success", "action": "filter", "filtered_data": filtered_data.to_dict()}