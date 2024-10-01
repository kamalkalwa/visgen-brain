import pyautogui
import pyperclip
from utils.logger import logger
from typing import Dict, Any
from tools.base import Base

class Desktop(Base):
    name = "desktop_control"
    description = "Control desktop applications using PyAutoGUI, including mouse clicks, typing, and various UI interactions"

    def __init__(self):
        super().__init__()
        pyautogui.PAUSE = 1  # Add a pause between PyAutoGUI commands for stability
        pyautogui.FAILSAFE = True  # Enable fail-safe feature

    async def execute(self, action: str, **kwargs) -> Dict[str, Any]:
        """
        Perform a desktop control action.

        Args:
            action (str): The action to perform.
            **kwargs: Action-specific parameters.

        Returns:
            Dict[str, Any]: The result of the action.
        """
        logger.info(f"Performing action: {action} with kwargs: {kwargs}")
        try:
            action_map = {
                "click": self.perform_click,
                "type": self.perform_text_input,
                "select": self.perform_dropdown_selection,
                "navigate": self.perform_navigation,
                "interact": self.perform_interactive_component,
                "form": self.perform_form_action,
                "media": self.perform_media_action,
                "accessibility": self.perform_accessibility_action
            }

            if action in action_map:
                return await action_map[action](**kwargs)
            else:
                raise ValueError(f"Unknown desktop control action: {action}")
        except Exception as e:
            return {"status": "error", "message": str(e)}
        
    async def perform_click(self, **kwargs) -> Dict[str, Any]:
        logger.info(f"Performing click with kwargs: {kwargs}")
        try:
            x, y = kwargs.get('position', pyautogui.position())
            click_type = kwargs.get('click_type', 'single')
            
            if click_type == 'single':
                pyautogui.click(x, y)
            elif click_type == 'double':
                pyautogui.doubleClick(x, y)
            elif click_type == 'right':
                pyautogui.rightClick(x, y)
            elif click_type == 'drag':
                end_x, end_y = kwargs.get('end_position', (x + 100, y + 100))
                pyautogui.dragTo(end_x, end_y, duration=1)

            return {"status": "success", "action": "click", "type": click_type}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def perform_text_input(self, **kwargs) -> Dict[str, Any]:
        logger.info(f"Performing text input with kwargs: {kwargs}")
        try:
            text = kwargs.get('text', '')
            
            if kwargs.get('paste', False):
                pyperclip.copy(text)
                pyautogui.hotkey('ctrl', 'v')
            else:
                pyautogui.write(text)

            if kwargs.get('format'):
                if 'bold' in kwargs['format']:
                    pyautogui.hotkey('ctrl', 'b')
                if 'italic' in kwargs['format']:
                    pyautogui.hotkey('ctrl', 'i')

            return {"status": "success", "action": "type", "text": text}
        except Exception as e:
            return {"status": "error", "message": str(e)}
        
    async def perform_dropdown_selection(self, **kwargs) -> Dict[str, Any]:
        # For desktop apps, we'll simulate dropdown interaction with keyboard
        logger.info(f"Performing dropdown selection with kwargs: {kwargs}")
        try:
            if kwargs.get('open', False):
                pyautogui.press('down')  # Open dropdown
            
            if kwargs.get('select'):
                for _ in range(kwargs.get('select_index', 1)):
                    pyautogui.press('down')
                pyautogui.press('enter')

            return {"status": "success", "action": "select"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
        
    async def perform_navigation(self, **kwargs) -> Dict[str, Any]:
        logger.info(f"Performing navigation with kwargs: {kwargs}")
        try:
            if kwargs.get('scroll'):
                pyautogui.scroll(kwargs['scroll'])
            elif kwargs.get('tab'):
                pyautogui.hotkey('ctrl', 'tab')

            return {"status": "success", "action": "navigate"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def perform_interactive_component(self, **kwargs) -> Dict[str, Any]:
        logger.info(f"Performing interactive component with kwargs: {kwargs}")
        try:
            if kwargs.get('slider'):
                pyautogui.moveRel(kwargs['slider'], 0, duration=0.5)
                pyautogui.click()
            elif kwargs.get('resize'):
                pyautogui.dragRel(kwargs['resize'][0], kwargs['resize'][1], duration=1)

            return {"status": "success", "action": "interact"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def perform_form_action(self, **kwargs) -> Dict[str, Any]:
        logger.info(f"Performing form action with kwargs: {kwargs}")
        try:
            if kwargs.get('submit'):
                pyautogui.press('enter')
            elif kwargs.get('reset'):
                pyautogui.hotkey('ctrl', 'a')
                pyautogui.press('delete')

            return {"status": "success", "action": "form"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def perform_media_action(self, **kwargs) -> Dict[str, Any]:
        logger.info(f"Performing media action with kwargs: {kwargs}")
        try:
            if kwargs.get('play'):
                pyautogui.press('space')  # Assuming space toggles play/pause
            elif kwargs.get('seek'):
                # This is a simplified example; actual implementation may vary based on the media player
                pyautogui.press('right', presses=kwargs['seek'])

            return {"status": "success", "action": "media"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def perform_accessibility_action(self, **kwargs) -> Dict[str, Any]:
        logger.info(f"Performing accessibility action with kwargs: {kwargs}")
        try:
            if kwargs.get('keyboard_nav'):
                pyautogui.press('tab')
            elif kwargs.get('zoom'):
                if kwargs['zoom'] > 100:
                    pyautogui.hotkey('ctrl', '+')
                else:
                    pyautogui.hotkey('ctrl', '-')

            return {"status": "success", "action": "accessibility"}
        except Exception as e:
            return {"status": "error", "message": str(e)}