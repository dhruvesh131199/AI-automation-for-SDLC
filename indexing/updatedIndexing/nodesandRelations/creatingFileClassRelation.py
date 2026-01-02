
class FileClassRelationMaker:

    def __init__(self, all_nodes):
        self.all_nodes = all_nodes

    def fileClassRelationsMaker(self):

        relations = []

        for i in self.all_nodes:
            if i['type'].startswith('class'):
                relation = {
                                "from": f"file:{i['file']}",
                                "to": i['id'],
                                "relation": "Contains"
                            }
                relations.append(relation)
            
        return relations
    