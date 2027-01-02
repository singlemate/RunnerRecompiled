"""Finder layout for dmgbuild. Coordinates are in points from the top left."""
format = "UDZO"
filesystem = "HFS+"
files = ["RunnerBuilder.app"]
symlinks = {"Applications": "/Applications"}
icon = "RunnerBuilder.app/Contents/Resources/runner.icns"
hide_extensions = ["RunnerBuilder.app"]
icon_locations = {"RunnerBuilder.app": (158, 162), "Applications": (482, 162)}
window_rect = ((160, 140), (640, 320))
default_view = "icon-view"
background = "install.png"
icon_size = 108
text_size = 14
show_toolbar = False
show_status_bar = False
show_pathbar = False
show_tab_view = False
show_sidebar = False
