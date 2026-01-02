import os
from tree_sitter import Language, Parser, Query, QueryCursor
import tree_sitter_c_sharp as tscsharp

# 1. Setup the Tree-sitter Parser
class NodesMaker:

    def __init__(self):
        self.CS_LANGUAGE = Language(tscsharp.language())
        self.parser = Parser(language = self.CS_LANGUAGE)
    
    def fileNodesMaker(self, projectFolder):
        #get cSharp files
        cSharp_files = []
        for root, dirs, files in os.walk(projectFolder):
            for file in files:
                if file.endswith(".cs"):
                    cSharp_files.append(os.path.join(root, file).replace("\\", "/"))

        fileNodes = []

        for f in cSharp_files:
            try:
                with open(f, "r", encoding="utf-8") as src:
                    code = src.read()
            except Exception as e:
                code = f"// Error reading file: {e}"

            fileNode = {
                "id": f"file:{f}",
                "file": f,
                "type": "File",
                "body": code,  # ⬅️ Add the full source code here
            }
            fileNodes.append(fileNode)

        return fileNodes

    def extractNodesFromFile(self, file_path, query):
        #To extract nodes from a single file
        with open(file_path, "rb") as f:
            code_bytes = f.read()
        
        tree = self.parser.parse(code_bytes)
        root_node = tree.root_node

        cursor = QueryCursor(query = query)
        matches = cursor.matches(node = root_node)

        nodes = []
        current_class = None  # keep track of which class we’re in

        for match_index, capture_dict in matches:
            #Create a node for each capture
            node_data = {"file": file_path}
            for capture_name, nodes_list in capture_dict.items():
                for node in nodes_list:
                    text = code_bytes[node.start_byte:node.end_byte].decode('utf8')

                    if capture_name == "class.name":
                        current_class = text
                        node_data["name"] = text
                        node_data["type"] = "class.name"

                    elif capture_name == "class.body":
                        #when class body, attach the whole body text and save node
                        node_data["body"] = text

                        if "name" in node_data and "type" in node_data and node_data["type"] == "class.name":
                            nodes.append(node_data)

                    elif capture_name == "method.name":
                        # attach class name if available
                        qualified_name = f"{current_class}.{text}" if current_class else text

                        node_data["name"] = text
                        node_data["methodWithClass"] = qualified_name
                        node_data["type"] = "method.name"

                    elif capture_name == "method.body":
                        #when method body, attach the whole body text and save node
                        node_data["body"] = text

                        if "name" in node_data and "type" in node_data and node_data["type"] == "method.name":
                            nodes.append(node_data)

        return nodes

    def idGenerator(self, node):
        file_path = node["file"].replace("\\", "/")
        node_type = node["type"].split(".")[0]  # "class.name" → "class"
        name_part = node.get("methodWithClass") if "methodWithClass" in node else node.get("name")
        return f"{node_type}:{file_path}/{name_part}"

    def classAndMethodExtractor(self, projectfolder):

        #get cSharp files
        cSharp_files = []
        for root, dirs, files in os.walk(projectfolder):
            for file in files:
                if file.endswith(".cs"):
                    cSharp_files.append(os.path.join(root, file).replace("\\", "/"))

        CSHARP_QUERY = Query(self.CS_LANGUAGE, """
            ;; Class definitions
            (class_declaration
                name: (identifier) @class.name
                body: (declaration_list) @class.body)

            ;; Method definitions
            (method_declaration
                name: (identifier) @method.name
                body: (block) @method.body)
        """)

        all_nodes = []
        for f in cSharp_files:
            all_nodes.extend(self.extractNodesFromFile(f, CSHARP_QUERY))

        #generating ids
        for node in all_nodes:
            node["id"] = self.idGenerator(node)

        return all_nodes








        