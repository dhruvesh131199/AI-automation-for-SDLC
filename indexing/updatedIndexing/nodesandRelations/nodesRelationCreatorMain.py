from .creatingAllTheNodes import NodesMaker
from .extractingClassesandMethods import ExtractingClassesandMethods
from .creatingInvocationRelations import InvocationRelationMaker
from .creatingFileClassRelation import FileClassRelationMaker
from .creatingClassMethodRelation import ClassMethodRelationMaker
import os

class NodesRelationCreatorMain:
    def __init__(self, projectPath):
        self.all_nodes = []
        self.relations = []
        self.projectPath = projectPath
        print(f"Project Path set to: {self.projectPath}")

    def createNodes(self):
        nodes_maker = NodesMaker()
        self.all_nodes = self.all_nodes + nodes_maker.classAndMethodExtractor(self.projectPath)
        self.all_nodes = self.all_nodes + nodes_maker.fileNodesMaker(self.projectPath)
        return self.all_nodes

    def classesMethodExtractor(self):
        extractor = ExtractingClassesandMethods(self.all_nodes)
        classesMethods = extractor.get_all_classes_and_methods()
        return classesMethods

    def createRelations(self):
        classesMethods = self.classesMethodExtractor()
        all_classes = classesMethods["classes"]
        all_methods = classesMethods["methods"]

        invocationRelationMaker = InvocationRelationMaker(all_classes, all_methods)
        fileClassRelationMaker = FileClassRelationMaker(self.all_nodes)
        classMethodRelationMaker = ClassMethodRelationMaker(self.all_nodes)

        self.relations = self.relations + invocationRelationMaker.invocationRelationsMaker(self.projectPath)
        self.relations = self.relations + fileClassRelationMaker.fileClassRelationsMaker()
        self.relations = self.relations + classMethodRelationMaker.classMethodRelationsMaker()

        return self.relations

    def getNodesAndRelations(self):
        nodes = self.createNodes()
        relations = self.createRelations()
        return nodes, relations


