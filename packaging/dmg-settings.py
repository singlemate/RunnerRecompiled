"""Finder layout for dmgbuild. Coordinates are in points from the top left."""
format = "UDZO"
filesystem = "HFS+"
files = ["RunnerBuilder.app"]
symlinks = {"Applications": "/Applications"}
icon = "RunnerBuilder.app/Contents/Resources/runner.icns"
icon_locations = {"RunnerBuilder.app": (202, 232), "Applications": (558, 232)}
window_rect = ((160, 140), (760, 440))
default_view = "icon-view"
background = "install.tiff"
icon_size = 112
text_size = 14
show_toolbar = False
show_status_bar = False
show_pathbar = False
show_tab_view = False
show_sidebar = False
