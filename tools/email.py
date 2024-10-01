import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, Any
from tools.base import Base
from utils.logger import logger

class Email(Base):
    name = "email"
    description = "Send and receive emails"

    def __init__(self, smtp_server: str, smtp_port: int, username: str, password: str):
        super().__init__()
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
        self.username = username
        self.password = password

    async def execute(self, action: str, **kwargs) -> Dict[str, Any]:
        logger.info(f"Performing email action: {action} with kwargs: {kwargs}")
        try:
            action_map = {
                "send": self.send_email
            }

            if action in action_map:
                return await action_map[action](**kwargs)
            else:
                raise ValueError(f"Unknown email action: {action}")
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def send_email(self, **kwargs) -> Dict[str, Any]:
        to_email = kwargs.get('to')
        subject = kwargs.get('subject')
        body = kwargs.get('body')

        msg = MIMEMultipart()
        msg['From'] = self.username
        msg['To'] = to_email
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'plain'))

        with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
            server.starttls()
            server.login(self.username, self.password)
            server.send_message(msg)

        return {"status": "success", "action": "send_email"}