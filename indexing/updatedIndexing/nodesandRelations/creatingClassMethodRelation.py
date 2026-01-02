class ClassMethodRelationMaker:
    def __init__(self, all_nodes):
        self.all_nodes = all_nodes

    def classMethodRelationsMaker(self):

        relations = []

        for i in self.all_nodes:
            if i['type'].startswith('method'):
                class_name = i['methodWithClass'].rsplit('.', 1)[0]
                class_id = f"class:{i['file']}/{class_name}"
                relation = {
                    "from": class_id,
                    "to": i['id'],
                    "relation": "Class Contains"
                }
                relations.append(relation)

        return relations