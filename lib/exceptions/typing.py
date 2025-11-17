from langchain_core.tools import ToolException

from lib.logs.structured_logging import can_log_request_data


class UserException(Exception):
    """Represent an exception that is raised by user's request.

    It's used for redacting user request from exception logging.
    """

    def __init__(self, message, user_message: str = None, *args: object):
        super().__init__(message, *args)
        self.user_message = user_message

    def __str__(self):
        if can_log_request_data():
            f"{self.message}: {self.details}"
        else:
            return self.message

    @property
    def user_message(self) -> str:
        return self.user_message or self.message


class SafeToolException(ToolException, UserException):
    pass
