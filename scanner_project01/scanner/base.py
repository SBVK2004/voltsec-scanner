# scanner/base.py

class BaseEngine:
    """
    A base engine class for scanner components.
    Other engine classes can inherit from this.
    """

    def __init__(self, name: str = "BaseEngine"):
        self.name = name

    def run(self, *args, **kwargs):
        """
        Default run method.
        Override this in child classes.
        """
        raise NotImplementedError("Run method must be implemented in the subclass.")


class Response:
    """
    A simple Response object for consistency.
    """

    def __init__(self, success: bool, message: str = "", data=None):
        self.success = success
        self.message = message
        self.data = data or {}

    def to_dict(self):
        return {
            "success": self.success,
            "message": self.message,
            "data": self.data,
        }
# scanner/engine/seq.py

class SeqEngine:
    """
    Dummy sequential engine (replace with real logic later).
    """

    def __init__(self):
        self.name = "SeqEngine"

    def run(self, target):
        # Just return dummy scan result
        return {
            "target": target,
            "status": "ok",
            "message": "SeqEngine ran successfully!"
        }
