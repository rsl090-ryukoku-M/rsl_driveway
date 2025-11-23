class UserMapper:
    def __init__(self, obj):
        self.obj = obj

    def as_dict(self):
        user = self.obj
        return {
            'id': user.id,
            'email': user.get_email(),
        }
