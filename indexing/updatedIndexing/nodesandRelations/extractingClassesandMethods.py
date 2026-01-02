class ExtractingClassesandMethods:
    
    def __init__(self, all_nodes):
        self.all_nodes = all_nodes

    def get_all_classes_and_methods(self):
        all_classes = {}
        all_methods = {}

        for i in self.all_nodes:
            if i['type'].startswith('class'):
                all_classes[i['name']] = {
                    'id': i['id'],
                    'file': i['file']
                }
            if i['type'].startswith('method'):
                all_methods[i["methodWithClass"]] = {
                    'id': i['id'],
                    'file': i['file']
                }

        return {"classes": all_classes, "methods": all_methods}