class AppError(Exception):
  status_code: int = 400

  def __init__(self, message: str):
    self.message = message
    super().__init__(message)


class BadRequestError(AppError):
  status_code = 400


class NotFoundError(AppError):
  status_code = 404
