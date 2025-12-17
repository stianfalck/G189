
"""
The code implements a tree-based, navigable menu system. It supports hierarchical submenus, 
 automatic back-navigation, highlighting, selection of items, and callbacks for actions. 
It's designed to be updated via directional and selection input,
 and can provide the current menu state in a package for external display or processing.

The system is designed with a MVC architecture in mind. Model gathers input data from Controller, 
 and passes input data to Menu, which interprets this data. Interpretation is then returned to Model,
 and Model State updates if necessary. View component then gathers Menu visualization data from Menu,
 which is used to display

In order for this system to work, it must be run by some Model containing a dictionary linking
 MenuItem callbacks to States

Example:

self.states = {
            "idle" : Idle,
            "calibrate" : Calibrate
        }
"""



# MenuItems represent a single entry in the menu tree. If a MenuItem contains other MenuItems, it 
# becomes a sub-menu. If a MenuItem contains a callback, it will call that function upon selection.


class MenuItem:
    def __init__(self, label="", callback=None):
        self.parent = None        # MenuItem
        self.children = []          # list of MenuItems
        self.label = label             # menu title
        self.callback = callback        # Key for some state stored in model state dict
    
    def addChild(self, child):
        child.parent = self
        self.children.append(child)

    
    def hasChildren(self):
        return bool(self.children)
    
    def getDisplayInfo(self):
        return {i: child.label for i, child in enumerate(self.children)}
        
    def getCallback(self):
        if self.callback is not None:
            return self.callback
        raise TypeError("callback not implemented")
        
    def onExit(self):
        pass

    def onEnter(self):
        pass


class MenuManager:
    def __init__(self, config):
        self.menu_tree = self._buildMenuTree(config)
        self.active_menu = self.menu_tree
        self.highlight_index = 0
    
    def _buildMenuTree(self, config, parent=None):
        """Recursively build menu items from config dict."""
        item = MenuItem(label=config["label"], callback=config.get("callback"))
        item.parent = parent

        # Build children recursively
        for child_conf in config.get("children", []):
            child_item = self._buildMenuTree(child_conf, parent=item)
            item.addChild(child_item)

        # If this item has children, add a "Back" item automatically
        if item.hasChildren() and parent is not None:
            back_item = MenuItem(label="Back", callback="back")
            back_item.parent = parent  # optional
            item.addChild(back_item)

        return item

    

    def update(self, input: tuple[int, bool]) -> str | None:
        highlighted_item = self.active_menu.children[self.highlight_index]
        if input[0] != 0:
            self.navigate(input)
        if input[1]:
            has_children = highlighted_item.hasChildren()
            if has_children:
                self.switchTo(highlighted_item)
                return None
            else:
                callback = highlighted_item.getCallback()
                return callback
        print("Highlighted item: ",highlighted_item.label)
        return None
    

    def navigate(self, input: tuple[int, bool]):
        self.highlight_index = (self.highlight_index + input[0]) % len(self.active_menu.children)
        # return self.highlight_index

    
    def switchTo(self, menuitem: MenuItem):
        self.active_menu.onExit()
        self.active_menu = menuitem
        self.highlight_index = 0
        self.active_menu.onEnter()
    
    def back(self):
        if self.active_menu.parent:
            self.active_menu = self.active_menu.parent
            self.highlight_index = 0
    

    def getMenuRenderData(self):
        return {
            "mode" : "menu",
            "menu_items": self.active_menu.getDisplayInfo(),
            "highlight_index": self.highlight_index
        }



"""
Example usage:


Menu config example:

MENU_CONFIG = {
    "label" : "MAIN MENU",
    "children" : [
        {
            "label" : "Calibrate System",
            "callback" : "calibrate"
        },
        {
            "label" : "Settings",
            "children" :[
                {
                    "label" : "Set DAC Range",
                    "callback" : "set_dac_range"
                }
            ]
        }
    ]
}

menu = MenuManager(MENU_CONFIG)

def update(self):

        action = None
            # Gather and translate user input into some action (ONLY when in idle state)

        if current_state.label == "idle":
            input = controller.gather_input()
            action = menu.update(input)
        
        if action is not None:
            if action == "back":
                menu.back()

"""