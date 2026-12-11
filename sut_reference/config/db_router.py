_PROJECTION_DATABASES = {
    "cacheprofile": "cache_db",
    "searchprofile": "search_db",
}


class ReferenceDatabaseRouter:

    def _database(self, app_label, model_name):
        if app_label == "projections":
            return _PROJECTION_DATABASES.get(model_name)
        return "default"

    def db_for_read(self, model, **hints):
        return self._database(model._meta.app_label, model._meta.model_name)

    def db_for_write(self, model, **hints):
        return self._database(model._meta.app_label, model._meta.model_name)

    def allow_relation(self, obj1, obj2, **hints):
        first = obj1._state.db or self.db_for_read(obj1)
        second = obj2._state.db or self.db_for_read(obj2)
        return first == second

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        return db == self._database(app_label, model_name)
