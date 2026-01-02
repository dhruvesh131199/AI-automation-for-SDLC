import os
from tree_sitter import Language, Parser, Query, QueryCursor
import tree_sitter_c_sharp as tscsharp

class InvocationRelationMaker:

    def __init__(self, classes, methods):
        self.CS_LANGUAGE = Language(tscsharp.language())
        self.parser = Parser(language = self.CS_LANGUAGE)
        self.classes = classes
        self.methods = methods
        self.variabletoClass = {}

    def variabletoClassMapper(self, projectFolder):

        CSHARP_QUERY = Query(self.CS_LANGUAGE, """
            ;; Field definitions   
                (field_declaration
                (variable_declaration
                    type: (identifier) @field.type
                    (variable_declarator
                    name: (identifier) @field.name)))  
        """)

        cSharp_files = []
        for root, dirs, files in os.walk(projectFolder):
            for file in files:
                if file.endswith(".cs"):
                    cSharp_files.append(os.path.join(root, file).replace("\\", "/"))

        for file_path in cSharp_files:

            with open(file_path, "rb") as f:
                code_bytes = f.read()

            tree = self.parser.parse(code_bytes)
            root_node = tree.root_node

            cursor = QueryCursor(query = CSHARP_QUERY)
            matches = cursor.matches(node = root_node)

            currentType = None

            variabletoClassMapper = {}

            for match_index, capture_dict in matches:
                for capture_name, nodes_list in capture_dict.items():
                    for node in nodes_list:
                        text = code_bytes[node.start_byte:node.end_byte].decode('utf8')

                        if capture_name == "field.type":
                            currentType = text
                        else:
                            if currentType in self.classes:
                                variabletoClassMapper[text] = currentType

            self.variabletoClass.update(variabletoClassMapper)

        return self.variabletoClass


    def invocationRelationsMaker(self, projectFolder):

        self.variabletoClassMapper(projectFolder)
        #Creating relations now

        CSHARP_QUERY = Query(self.CS_LANGUAGE, """
        ;;Class definition
            (class_declaration
                name: (identifier) @class.name)

        ;;method definition
            (method_declaration
                    name: (identifier) @method.name)

        ;;invocation definition 
            (invocation_expression
                function: (member_access_expression
                    expression: (identifier) @object.called
                    name: (identifier) @method.called
                ))
        """)

        #Creating the files path

        cSharp_files = []
        for root, dirs, files in os.walk(projectFolder):
            for file in files:
                if file.endswith(".cs"):
                    cSharp_files.append(os.path.join(root, file).replace("\\", "/"))

        invocationRelations = []

        for file_path in cSharp_files:

            with open(file_path, "rb") as f:
                code_bytes = f.read()

            tree = self.parser.parse(code_bytes)
            root_node = tree.root_node

            cursor = QueryCursor(query = CSHARP_QUERY)
            matches = cursor.matches(node = root_node)

            currentClass = None
            currentMethod = None
            currentType = None

            for match_index, capture_dict in matches:
                for capture_name, nodes_list in capture_dict.items():
                    for node in nodes_list:
                        text = code_bytes[node.start_byte:node.end_byte].decode('utf8')

                        if capture_name == "class.name":
                            currentClass = text
                        elif capture_name == "method.name":
                            currentMethod = f"{currentClass}.{text}"
                        elif capture_name == "object.called":
                            currentType = self.variabletoClass[text] if text in self.variabletoClass else None
                        elif capture_name == "method.called":
                            if currentMethod in self.methods and currentType is not None and f"{currentType}.{text}" in self.methods:
                                relation = {
                                    "from": self.methods[currentMethod]["id"],
                                    "to": self.methods[f"{currentType}.{text}"]["id"],
                                    "relation": "Calls"
                                }
                                invocationRelations.append(relation)

        return invocationRelations