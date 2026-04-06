import clr
clr.AddReference('RevitAPI')
clr.AddReference('RevitAPIUI')

import Autodesk.Revit.DB as DB
from Autodesk.Revit.DB import ViewDuplicateOption, ViewType
from System.Collections.Generic import List

# Get the current document
doc = DocumentManager.Instance.CurrentDBDocument
uiapp = DocumentManager.Instance.CurrentUIApplication
app = uiapp.Application

# Input parameters
excel_file = IN[0]  # File path to Excel
sheet_name = IN[1] if len(IN) > 1 else "Sheet1"  # Sheet name
view_data = IN[2] if len(IN) > 2 else IN[0]   # List of view data from Excel

# Create a transaction
transaction = DB.Transaction(doc, "Create Views from Excel")
transaction.Start()

try:
    # Helper function: Get level by name
    def get_level_by_name(level_name):
        """Find a level by its name"""
        levels = DB.FilteredElementCollector(doc).OfClass(DB.Level).ToElements()
        for level in levels:
            if level.Name.strip() == level_name.strip():
                return level
        return None
    
    # Helper function: Get view by name
    def get_view_by_name(view_name):
        """Find a view by its name (non-template views only)"""
        views = DB.FilteredElementCollector(doc).OfClass(DB.View).ToElements()
        for view in views:
            if view.Name.strip() == view_name.strip() and not view.IsTemplate:
                return view
        return None
    
    # Helper function: Get view family type
    def get_view_family_type(view_family):
        """Get the first available view family type"""
        collector = DB.FilteredElementCollector(doc).OfClass(DB.ViewFamilyType)
        for vft in collector:
            if vft.ViewFamily == view_family:
                return vft
        return collector.FirstElement()
    
    created_views = []
    
    # Process each row in Excel data
    if isinstance(view_data[0], list):
        rows = view_data
    else:
        rows = [view_data]
    
    for idx, row in enumerate(rows):
        try:
            # Parse row data
            view_name = str(row[0]).strip() if row[0] else "View_{}".format(idx)
            view_type = str(row[1]).strip().lower() if len(row) > 1 else "floorplan"
            level_name = str(row[2]).strip() if len(row) > 2 else ""
            parent_view_name = str(row[3]).strip() if len(row) > 3 and row[3] else None
            scale = str(row[4]).strip() if len(row) > 4 else "1:100"
            
            # Validate inputs
            if not view_name or view_name == "View Name":
                continue
            
            # Check if view already exists
            existing_view = get_view_by_name(view_name)
            if existing_view:
                created_views.append("SKIPPED: View '{}' already exists".format(view_name))
                continue
            
            # Handle dependent view creation
            if parent_view_name:
                parent_view = get_view_by_name(parent_view_name)
                if parent_view and not parent_view.IsDependent:
                    try:
                        # Duplicate parent as dependent
                        new_view_id = parent_view.Duplicate(ViewDuplicateOption.AsDependent)
                        new_view = doc.GetElement(new_view_id)
                        new_view.Name = view_name
                        created_views.append("SUCCESS: Created Dependent View: {}".format(view_name))
                    except Exception as e:
                        created_views.append("ERROR (Dependent): {} - {}".format(view_name, str(e)))
                else:
                    created_views.append("ERROR: Parent view '{}' not found or is dependent".format(parent_view_name))
            else:
                # Create primary view
                try:
                    if view_type == "floorplan":
                        # Get level
                        level = get_level_by_name(level_name)
                        if not level:
                            created_views.append("ERROR: Level '{}' not found".format(level_name))
                            continue
                        
                        # Create floor plan
                        new_view = DB.ViewPlan.CreateFloorPlan(doc, DB.ViewFamily.FloorPlan, level)
                        new_view.Name = view_name
                        created_views.append("SUCCESS: Created Floor Plan: {}".format(view_name))
                    
                    elif view_type == "section":
                        # Create section view
                        vft = get_view_family_type(DB.ViewFamily.Section)
                        if vft:
                            new_view = DB.View.Create(doc, vft)
                            new_view.Name = view_name
                            created_views.append("SUCCESS: Created Section: {}".format(view_name))
                        else:
                            created_views.append("ERROR: No Section view family type found")
                    
                    elif view_type == "elevation":
                        # Create elevation view
                        vft = get_view_family_type(DB.ViewFamily.Elevation)
                        if vft:
                            new_view = DB.View.Create(doc, vft)
                            new_view.Name = view_name
                            created_views.append("SUCCESS: Created Elevation: {}".format(view_name))
                        else:
                            created_views.append("ERROR: No Elevation view family type found")
                    
                    elif view_type == "schedule":
                        # Create schedule view
                        vft = get_view_family_type(DB.ViewFamily.Schedule)
                        if vft:
                            new_view = DB.View.Create(doc, vft)
                            new_view.Name = view_name
                            created_views.append("SUCCESS: Created Schedule: {}".format(view_name))
                        else:
                            created_views.append("ERROR: No Schedule view family type found")
                    
                    else:
                        created_views.append("ERROR: Unsupported view type: {}".format(view_type))
                
                except Exception as e:
                    created_views.append("ERROR (Primary): {} - {}".format(view_name, str(e)))
        
        except Exception as e:
            created_views.append("ERROR: Row {} - {}".format(idx, str(e)))
    
    transaction.Commit()
    OUT = created_views

except Exception as e:
    transaction.RollBack()
    OUT = ["FATAL ERROR: {}".format(str(e))]