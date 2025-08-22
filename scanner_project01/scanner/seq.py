

class ScopeGenerator:
    def __init__(self):
        self.scopes = []

    def add_scope(self, target):
        """Add a target (domain, IP, etc.) to the scope list"""
        if target not in self.scopes:
            self.scopes.append(target)

    def get_scopes(self):
        """Return all added scopes"""
        return self.scopes

    def clear_scopes(self):
        """Clear all stored scopes"""
        self.scopes = []
