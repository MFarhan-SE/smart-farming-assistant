class FarmError(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.message = message


class InvalidInputError(FarmError):
    def __init__(self, message):
        super().__init__(message)


class WeatherAPIError(FarmError):
    def __init__(self, message):
        super().__init__(message)


class DatabaseError(FarmError):
    def __init__(self, message):
        super().__init__(message)
