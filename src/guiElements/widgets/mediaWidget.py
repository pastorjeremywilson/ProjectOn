import os
import re
import shutil
from bisect import bisect_left
from os.path import exists
from threading import Thread
from xml.etree import ElementTree

from PyQt5.QtCore import Qt, QSize, QPoint
from PyQt5.QtGui import QPixmap, QIcon, QFont, QPainter, QBrush, QColor, QImage
from PyQt5.QtWidgets import QTabWidget, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton, \
    QListWidgetItem, QComboBox, QTextEdit, QAbstractItemView, QDialog, QFileDialog, QMessageBox, \
    QApplication, QTreeWidgetItem, QTreeWidgetItemIterator

from dataHandling import parsers, declarations
from dataHandling.databaseFunctions import get_all_songs, get_all_custom_slides, get_all_images, get_all_videos, \
    get_all_web, get_folders, save_image, save_video, save_web_item
from dataHandling.declarations import SLIDE_DATA_DEFAULTS
from dataHandling.parsers import split_scripture_string, parse_song_data
from guiElements.widgets.editWidget import EditWidget
from dataHandling.getScripture import GetScripture
from guiElements.widgets.widgets import AutoSelectLineEdit, StandardItemWidget, SimpleSplash, CustomTreeWidget


class MediaWidget(QTabWidget):
    """
    Creates a custom QTabWidget to hold the various types of media that can be displayed.
    """
    song_data = None
    passages = None

    def __init__(self, gui):
        """
        Creates a custom QTabWidget to hold the various types of media that can be displayed.
        :param guiElements.GUI gui: The current instance of GUI
        """
        super().__init__()
        self.gui = gui
        self.setFont(self.gui.standard_font)
        self.setObjectName('media_widget')
        self.setTabShape(QTabWidget.TabShape.Rounded)
        self.song_list_items = []

        self.formatted_reference = None
        self.scripture_text_edited = False

        self.init_components()

    def init_components(self):
        """
        Calls for the creation of all media tabs contained in this widget.
        """
        self.setObjectName('media_widget')

        self.gui.main.update_status_signal.emit('Loading Songs', 'info')
        self.addTab(self.make_song_tab(), 'Songs')
        self.gui.main.update_status_signal.emit('Loading Bible', 'info')
        self.addTab(self.make_scripture_tab(), 'Bible')
        self.gui.main.update_status_signal.emit('Loading Custom Slides', 'info')
        self.addTab(self.make_custom_tab(), 'Custom Slides')
        self.gui.main.update_status_signal.emit('Loading Images', 'info')
        self.addTab(self.make_image_tab(), 'Images')
        self.gui.main.update_status_signal.emit('Loading Videos', 'info')
        self.addTab(self.make_video_tab(), 'Videos')
        self.gui.main.update_status_signal.emit('Loading Web Slides', 'info')
        self.addTab(self.make_web_tab(), 'Web Slides')

    def make_song_tab(self):
        """
        Creates the song widget to be used in the song tab of this widget.
        :return QWidget: The song widget
        """
        song_widget = QWidget()
        song_widget.setObjectName('tab_widget')
        song_widget.setAutoFillBackground(True)
        song_layout = QVBoxLayout()
        song_widget.setLayout(song_layout)

        add_button = QPushButton()
        add_button.setIcon(QIcon('resources/gui_icons/add_icon.svg'))
        add_button.setToolTip('Add a New Song')
        add_button.setIconSize(QSize(20, 20))
        add_button.setFixedSize(30, 30)
        add_button.clicked.connect(lambda: self.add_item('song'))
        song_layout.addWidget(add_button)

        search_widget = QWidget()
        search_layout = QHBoxLayout()
        search_widget.setLayout(search_layout)
        song_layout.addWidget(search_widget)

        search_label = QLabel('Search:')
        search_label.setFont(self.gui.standard_font)
        search_layout.addWidget(search_label)

        self.search_line_edit = AutoSelectLineEdit()
        self.search_line_edit.setFont(self.gui.standard_font)
        self.search_line_edit.textChanged.connect(self.song_search)
        search_layout.addWidget(self.search_line_edit)

        clear_search_button = QPushButton()
        clear_search_button.setIcon(QIcon('resources/gui_icons/x_icon.svg'))
        clear_search_button.setToolTip('Clear Song Search')
        clear_search_button.setIconSize(QSize(20, 20))
        clear_search_button.setFixedSize(30, 30)
        clear_search_button.clicked.connect(self.search_line_edit.clear)
        search_layout.addWidget(clear_search_button)

        button_widget = QWidget()
        button_widget.setLayout(QHBoxLayout())
        song_layout.addWidget(button_widget)

        add_folder_button = QPushButton()
        add_folder_button.setIcon(QIcon('resources/gui_icons/new_folder.svg'))
        add_folder_button.setIconSize(QSize(20, 20))
        add_folder_button.setFixedSize(30, 30)
        add_folder_button.setToolTip('Add a new folder')
        button_widget.layout().addWidget(add_folder_button)
        button_widget.layout().addStretch()

        add_to_service_button = QPushButton()
        add_to_service_button.setIcon(QIcon('resources/gui_icons/add_to_service_icon.svg'))
        add_to_service_button.setToolTip('Add Song to Service')
        add_to_service_button.setIconSize(QSize(20, 20))
        add_to_service_button.setFixedSize(30, 30)
        add_to_service_button.clicked.connect(self.add_song_to_service)
        button_widget.layout().addWidget(add_to_service_button)
        button_widget.layout().addStretch()

        send_to_live_button = QPushButton()
        send_to_live_button.setIcon(QIcon('resources/gui_icons/send_to_live_icon.svg'))
        send_to_live_button.setToolTip('Send Song to Live')
        send_to_live_button.setIconSize(QSize(20, 20))
        send_to_live_button.setFixedSize(30, 30)
        send_to_live_button.clicked.connect(self.send_to_live)
        button_widget.layout().addWidget(send_to_live_button)

        self.song_list = CustomTreeWidget(self.gui)
        self.song_list.setFont(self.gui.standard_font)
        self.song_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.song_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.song_list.verticalScrollBar().setSingleStep(10)
        self.song_list.setDragEnabled(True)
        song_layout.addWidget(self.song_list)

        add_folder_button.clicked.connect(self.song_list.add_folder)
        self.populate_song_list()

        return song_widget

    def make_scripture_tab(self):
        """
        Creates the scripture widget to be used in the scripture tab of this widget.
        :return QWidget: The scripture widget
        """
        scripture_widget = QWidget()
        scripture_widget.setObjectName('tab_widget')
        scripture_widget.setAutoFillBackground(True)
        scripture_layout = QVBoxLayout()
        scripture_layout.setSpacing(0)
        scripture_layout.setContentsMargins(10, 0, 10, 10)
        scripture_widget.setLayout(scripture_layout)

        bible_selector_widget = QWidget()
        bible_selector_layout = QHBoxLayout()
        bible_selector_widget.setLayout(bible_selector_layout)
        scripture_layout.addWidget(bible_selector_widget)

        bible_selector_label = QLabel('Choose Bible:')
        bible_selector_label.setFont(self.gui.standard_font)
        bible_selector_layout.addWidget(bible_selector_label)

        self.bible_selector_combobox = QComboBox()
        self.bible_selector_combobox.setFont(self.gui.standard_font)
        bibles = self.get_bibles()

        if len(bibles) > 0 and len(bibles[0]) > 0:
            for bible in bibles:
                self.bible_selector_combobox.addItem(bible[1])
                self.bible_selector_combobox.setItemData(
                    self.bible_selector_combobox.count() - 1, bible[0], Qt.ItemDataRole.UserRole)
            default_bible_exists = False
            if 'default_bible' in self.gui.main.settings.keys():
                if exists(self.gui.main.settings['default_bible']):
                    tree = ElementTree.parse(self.gui.main.settings['default_bible'])
                    root = tree.getroot()
                    name = root.attrib['biblename']
                    self.bible_selector_combobox.setCurrentText(name)
                    default_bible_exists = True
            if not default_bible_exists:
                self.gui.main.settings['default_bible'] = bibles[0][0]
                self.bible_selector_combobox.setCurrentIndex(0)
                self.gui.main.save_settings()

        self.bible_selector_combobox.currentIndexChanged.connect(self.change_bible)
        bible_selector_layout.addWidget(self.bible_selector_combobox)

        default_bible_button = QPushButton('Set As Default')
        default_bible_button.setFont(self.gui.standard_font)
        default_bible_button.clicked.connect(self.set_default_bible)
        bible_selector_layout.addWidget(default_bible_button)
        bible_selector_layout.addStretch()

        bible_search_widget = QWidget()
        bible_search_layout = QHBoxLayout()
        bible_search_layout.setContentsMargins(10, 0, 10, 0)
        bible_search_widget.setLayout(bible_search_layout)
        scripture_layout.addWidget(bible_search_widget)

        bible_search_label = QLabel('Enter Passage:')
        bible_search_label.setFont(self.gui.standard_font)
        bible_search_layout.addWidget(bible_search_label)

        self.bible_search_line_edit = AutoSelectLineEdit()
        self.bible_search_line_edit.setFont(self.gui.standard_font)
        self.bible_search_line_edit.textEdited.connect(self.get_scripture)
        self.bible_search_line_edit.textChanged.connect(self.get_scripture)
        bible_search_layout.addWidget(self.bible_search_line_edit)

        clear_search_button = QPushButton()
        clear_search_button.setIcon(QIcon('resources/gui_icons/x_icon.svg'))
        clear_search_button.setToolTip('Clear Passage Search')
        clear_search_button.setIconSize(QSize(20, 20))
        clear_search_button.setFixedSize(30, 30)
        clear_search_button.clicked.connect(self.bible_search_line_edit.clear)
        bible_search_layout.addWidget(clear_search_button)

        self.bible_search_status_label = QLabel()
        self.bible_search_status_label.setFont(QFont('Helvetica', 8))
        scripture_layout.addWidget(self.bible_search_status_label)

        button_widget = QWidget()
        button_layout = QHBoxLayout()
        button_widget.setLayout(button_layout)
        scripture_layout.addWidget(button_widget)

        self.add_to_service_button = QPushButton()
        self.add_to_service_button.setIcon(QIcon('resources/gui_icons/add_to_service_icon.svg'))
        self.add_to_service_button.setToolTip('Add this Passage to the Service')
        self.add_to_service_button.setIconSize(QSize(20, 20))
        self.add_to_service_button.setFixedSize(30, 30)
        self.add_to_service_button.clicked.connect(self.add_scripture_to_service)
        button_layout.addWidget(self.add_to_service_button)
        button_layout.addStretch()

        self.send_to_live_button = QPushButton()
        self.send_to_live_button.setIcon(QIcon('resources/gui_icons/send_to_live_icon.svg'))
        self.send_to_live_button.setToolTip('Send to Live')
        self.send_to_live_button.setIconSize(QSize(20, 20))
        self.send_to_live_button.setFixedSize(30, 30)
        self.send_to_live_button.clicked.connect(self.send_scripture_to_live)
        button_layout.addWidget(self.send_to_live_button)

        self.scripture_text_edit = QTextEdit()
        self.scripture_text_edit.setFont(self.gui.standard_font)
        self.scripture_text_edit.textChanged.connect(self.text_edited)
        scripture_layout.addWidget(self.scripture_text_edit)

        return scripture_widget

    def make_custom_tab(self):
        """
        Creates the custom slide widget to be used in the custom slide tab of this widget.
        :return QWidget: The custom slide widget
        """
        custom_widget = QWidget()
        custom_widget.setObjectName('tab_widget')
        custom_widget.setAutoFillBackground(True)
        custom_layout = QVBoxLayout()
        custom_widget.setLayout(custom_layout)

        add_custom_button = QPushButton()
        add_custom_button.setIcon(QIcon('resources/gui_icons/add_icon.svg'))
        add_custom_button.setToolTip('Create a New Custom Slide')
        add_custom_button.setIconSize(QSize(20, 20))
        add_custom_button.setFixedSize(30, 30)
        add_custom_button.clicked.connect(lambda: self.add_item('custom'))
        custom_layout.addWidget(add_custom_button)

        button_widget = QWidget()
        button_widget.setLayout(QHBoxLayout())
        custom_layout.addWidget(button_widget)

        add_folder_button = QPushButton()
        add_folder_button.setIcon(QIcon('resources/gui_icons/new_folder.svg'))
        add_folder_button.setIconSize(QSize(20, 20))
        add_folder_button.setFixedSize(30, 30)
        add_folder_button.setToolTip('Add a new folder')
        button_widget.layout().addWidget(add_folder_button)
        button_widget.layout().addStretch()

        add_to_service_button = QPushButton()
        add_to_service_button.setIcon(QIcon('resources/gui_icons/add_to_service_icon.svg'))
        add_to_service_button.setToolTip('Add Custom Slide to Service')
        add_to_service_button.setIconSize(QSize(20, 20))
        add_to_service_button.setFixedSize(30, 30)
        add_to_service_button.clicked.connect(self.add_custom_to_service)
        button_widget.layout().addWidget(add_to_service_button)
        button_widget.layout().addStretch()

        send_to_live_button = QPushButton()
        send_to_live_button.setIcon(QIcon('resources/gui_icons/send_to_live_icon.svg'))
        send_to_live_button.setToolTip('Send Custom Slide to Live')
        send_to_live_button.setIconSize(QSize(20, 20))
        send_to_live_button.setFixedSize(30, 30)
        send_to_live_button.clicked.connect(self.send_to_live)
        button_widget.layout().addWidget(send_to_live_button)

        self.custom_list = CustomTreeWidget(self.gui)
        self.custom_list.setFont(self.gui.standard_font)
        self.custom_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.custom_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.custom_list.verticalScrollBar().setSingleStep(10)
        self.custom_list.setDragEnabled(True)
        custom_layout.addWidget(self.custom_list)

        add_folder_button.clicked.connect(self.custom_list.add_folder)
        self.populate_custom_list()

        return custom_widget

    def make_image_tab(self):
        """
        Creates the image widget to be used in the image tab of this widget.
        :return QWidget: The image widget
        """
        image_widget = QWidget()
        image_widget.setObjectName('tab_widget')
        image_widget.setAutoFillBackground(True)
        image_layout = QVBoxLayout()
        image_widget.setLayout(image_layout)

        add_image_button = QPushButton()
        add_image_button.setIcon(QIcon('resources/gui_icons/add_icon.svg'))
        add_image_button.setToolTip('Import an Image')
        add_image_button.setIconSize(QSize(20, 20))
        add_image_button.setFixedSize(30, 30)
        add_image_button.clicked.connect(self.add_image)
        image_layout.addWidget(add_image_button)

        button_widget = QWidget()
        button_widget.setLayout(QHBoxLayout())
        image_layout.addWidget(button_widget)

        add_folder_button = QPushButton()
        add_folder_button.setIcon(QIcon('resources/gui_icons/new_folder.svg'))
        add_folder_button.setIconSize(QSize(20, 20))
        add_folder_button.setFixedSize(30, 30)
        add_folder_button.setToolTip('Add a new folder')
        button_widget.layout().addWidget(add_folder_button)
        button_widget.layout().addStretch()

        add_to_service_button = QPushButton()
        add_to_service_button.setIcon(QIcon('resources/gui_icons/add_to_service_icon.svg'))
        add_to_service_button.setToolTip('Add Image to Service')
        add_to_service_button.setIconSize(QSize(20, 20))
        add_to_service_button.setFixedSize(30, 30)
        add_to_service_button.clicked.connect(self.add_image_to_service)
        button_widget.layout().addWidget(add_to_service_button)
        button_widget.layout().addStretch()

        send_to_live_button = QPushButton()
        send_to_live_button.setIcon(QIcon('resources/gui_icons/send_to_live_icon.svg'))
        send_to_live_button.setToolTip('Send Image to Live')
        send_to_live_button.setIconSize(QSize(20, 20))
        send_to_live_button.setFixedSize(30, 30)
        send_to_live_button.clicked.connect(self.send_to_live)
        button_widget.layout().addWidget(send_to_live_button)

        self.image_list = CustomTreeWidget(self.gui)
        self.image_list.setFont(self.gui.standard_font)
        self.image_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.image_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.image_list.verticalScrollBar().setSingleStep(10)
        self.image_list.setDragEnabled(True)
        image_layout.addWidget(self.image_list)

        add_folder_button.clicked.connect(self.image_list.add_folder)
        self.populate_image_list()

        return image_widget

    def make_video_tab(self):
        """
        Creates the video widget to be used in the video tab of this widget.
        :return QWidget: The video widget
        """
        video_widget = QWidget()
        video_widget.setObjectName('tab_widget')
        video_widget.setAutoFillBackground(True)
        video_layout = QVBoxLayout()
        video_widget.setLayout(video_layout)

        add_video_button = QPushButton()
        add_video_button.setIcon(QIcon('resources/gui_icons/add_icon.svg'))
        add_video_button.setToolTip('Import a Video')
        add_video_button.setIconSize(QSize(20, 20))
        add_video_button.setFixedSize(30, 30)
        add_video_button.clicked.connect(self.add_video)
        video_layout.addWidget(add_video_button)

        button_widget = QWidget()
        button_widget.setLayout(QHBoxLayout())
        video_layout.addWidget(button_widget)

        add_folder_button = QPushButton()
        add_folder_button.setIcon(QIcon('resources/gui_icons/new_folder.svg'))
        add_folder_button.setIconSize(QSize(20, 20))
        add_folder_button.setFixedSize(30, 30)
        add_folder_button.setToolTip('Add a new folder')
        button_widget.layout().addWidget(add_folder_button)
        button_widget.layout().addStretch()

        add_to_service_button = QPushButton()
        add_to_service_button.setIcon(QIcon('resources/gui_icons/add_to_service_icon.svg'))
        add_to_service_button.setToolTip('Add Video to Service')
        add_to_service_button.setIconSize(QSize(20, 20))
        add_to_service_button.setFixedSize(30, 30)
        add_to_service_button.clicked.connect(self.add_video_to_service)
        button_widget.layout().addWidget(add_to_service_button)
        button_widget.layout().addStretch()

        send_to_live_button = QPushButton()
        send_to_live_button.setIcon(QIcon('resources/gui_icons/send_to_live_icon.svg'))
        send_to_live_button.setToolTip('Send Video to Live')
        send_to_live_button.setIconSize(QSize(20, 20))
        send_to_live_button.setFixedSize(30, 30)
        send_to_live_button.clicked.connect(self.send_to_live)
        button_widget.layout().addWidget(send_to_live_button)

        self.video_list = CustomTreeWidget(self.gui)
        self.video_list.setFont(self.gui.standard_font)
        self.video_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.video_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.video_list.verticalScrollBar().setSingleStep(10)
        self.video_list.setDragEnabled(True)
        video_layout.addWidget(self.video_list)

        add_folder_button.clicked.connect(self.video_list.add_folder)
        self.populate_video_list()

        return video_widget

    def make_web_tab(self):
        """
        Creates the web widget to be used in the web tab of this widget.
        :return QWidget: The web widget
        """
        web_widget = QWidget()
        web_widget.setObjectName('tab_widget')
        web_widget.setAutoFillBackground(True)
        web_layout = QVBoxLayout()
        web_widget.setLayout(web_layout)

        add_web_button = QPushButton()
        add_web_button.setIcon(QIcon('resources/gui_icons/add_icon.svg'))
        add_web_button.setToolTip('Create a New Web Slide')
        add_web_button.setIconSize(QSize(20, 20))
        add_web_button.setFixedSize(30, 30)
        add_web_button.clicked.connect(self.add_web)
        web_layout.addWidget(add_web_button)

        button_widget = QWidget()
        button_widget.setLayout(QHBoxLayout())
        web_layout.addWidget(button_widget)

        add_folder_button = QPushButton()
        add_folder_button.setIcon(QIcon('resources/gui_icons/new_folder.svg'))
        add_folder_button.setIconSize(QSize(20, 20))
        add_folder_button.setFixedSize(30, 30)
        add_folder_button.setToolTip('Add a new folder')
        button_widget.layout().addWidget(add_folder_button)
        button_widget.layout().addStretch()

        add_to_service_button = QPushButton()
        add_to_service_button.setIcon(QIcon('resources/gui_icons/add_to_service_icon.svg'))
        add_to_service_button.setToolTip('Add Web Page to Service')
        add_to_service_button.setIconSize(QSize(20, 20))
        add_to_service_button.setFixedSize(30, 30)
        add_to_service_button.clicked.connect(self.add_web_to_service)
        button_widget.layout().addWidget(add_to_service_button)
        button_widget.layout().addStretch()

        send_to_live_button = QPushButton()
        send_to_live_button.setIcon(QIcon('resources/gui_icons/send_to_live_icon.svg'))
        send_to_live_button.setToolTip('Send Video to Live')
        send_to_live_button.setIconSize(QSize(20, 20))
        send_to_live_button.setFixedSize(30, 30)
        send_to_live_button.clicked.connect(self.send_to_live)
        button_widget.layout().addWidget(send_to_live_button)

        self.web_list = CustomTreeWidget(self.gui)
        self.video_list.setFont(self.gui.standard_font)
        self.video_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.video_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.video_list.verticalScrollBar().setSingleStep(10)
        self.video_list.setDragEnabled(True)
        web_layout.addWidget(self.web_list)

        add_folder_button.clicked.connect(self.web_list.add_folder)
        self.populate_web_list()

        return web_widget

    def song_search(self):
        """
        Method that retrieves the current text in the song widget's search_line_edit and shows/hides songs that match
        it. Every search word has to be found in a song for that song to be shown, which keeps unrelated songs out of
        the results. Quoted text is searched for as an exact phrase (i.e. "amazing grace").

        Results are ranked by where the text was found: whole words in the title rank highest, followed by words the
        title begins with, titles containing the text, whole words in the lyrics, words the lyrics begin with, and
        finally partial lyric matches. The ranking is handed to the QTreeWidget's custom_sort() so that the best
        matches bubble to the top.
        """
        search_string = self.search_line_edit.text().strip()
        if len(search_string) == 0:
            if len(self.search_line_edit.text()) > 0:
                self.search_line_edit.clear()
            self.clear_song_search()
            return

        search_terms = self.get_song_search_terms(search_string)
        if len(search_terms) == 0:
            self.clear_song_search()
            return

        # the index is built in a background thread, so build it here if the user types before it is ready
        if len(self.song_list_items) == 0:
            self.build_song_search_index()

        song_scores = {}
        for song in self.song_list_items:
            score = 0
            for term in search_terms:
                term_score = self.score_song_match(song, term)
                if term_score == 0:
                    # every term has to be found, otherwise the song is not a match
                    score = 0
                    break
                score += term_score
            if score > 0:
                song_scores[song['title']] = score

        # sort by how well the song matches, using the title to break ties so the order never changes between searches
        sorted_songs = sorted(song_scores.items(), key=lambda song: (-song[1], song[0].lower()))

        show_list_rankings = {}
        for rank, (title, score) in enumerate(sorted_songs):
            show_list_rankings[title] = f'{1000 + rank:06d}'

        # hide whichever items aren't in the list of titles, and hide folders that have no matching songs
        folder_counter = 0
        for i in range(self.song_list.topLevelItemCount()):
            item = self.song_list.topLevelItem(i)
            item_data = item.data(0, Qt.ItemDataRole.UserRole)
            if item_data['type'] == 'folder':
                found_in_folder = False
                for j in range(item.childCount()):
                    child_title = item.child(j).data(0, Qt.ItemDataRole.UserRole)['title']
                    child_found = child_title in show_list_rankings
                    item.child(j).setHidden(not child_found)
                    found_in_folder = found_in_folder or child_found
                item.setHidden(not found_in_folder)
                item.setExpanded(found_in_folder)
                if found_in_folder:
                    # folders are ranked ahead of songs, in the order they appear in the list of folders
                    show_list_rankings[item_data['title']] = f'{folder_counter:06d}'
                    folder_counter += 1
            else:
                item.setHidden(item_data['title'] not in show_list_rankings)

        self.song_list.custom_sort(show_list_rankings)

    def clear_song_search(self):
        """
        Removes any hiding/sorting the song search applied so that every song and folder is shown again.
        """
        for i in range(self.song_list.topLevelItemCount()):
            item = self.song_list.topLevelItem(i)
            item.setHidden(False)
            for j in range(item.childCount()):
                item.child(j).setHidden(False)
        self.song_list.custom_sort()

    @staticmethod
    def get_song_search_terms(search_string: str) -> list:
        """
        Turns the text of the search line edit into the list of terms to search for. Quoted text is kept together as
        a single phrase, and the rest of the text is split on whitespace.
        :param str search_string: The current text of the search line edit
        :return list: The cleaned terms to search for
        """
        search_terms = []
        for phrase in re.findall(r'"([^"]+)"', search_string):
            clean_phrase = MediaWidget.clean_search_text(phrase)
            if len(clean_phrase) > 0 and clean_phrase not in search_terms:
                search_terms.append(clean_phrase)

        unquoted_text = re.sub(r'"[^"]*"', ' ', search_string).replace('"', ' ')
        for word in MediaWidget.clean_search_text(unquoted_text).split(' '):
            if len(word) > 0 and word not in search_terms:
                search_terms.append(word)

        return search_terms

    @staticmethod
    def clean_search_text(text: str) -> str:
        """
        Normalizes a song's title or lyrics for searching. The text is lowercased, html tags, html entities, and song
        segment markers (i.e. [v1] or [Verse 1]) are removed, and punctuation becomes whitespace so that searches
        line up with whole words.
        :param str text: The text to clean
        :return str: The cleaned text
        """
        if not text:
            return ''
        text = text.lower().replace('\u2019', "'").replace('\u2018', "'")
        text = re.sub(r'<[^>]*>', ' ', text)
        text = re.sub(r'\[[^\]]*\]', ' ', text)
        text = re.sub(r'&[a-z]+;', ' ', text)
        text = re.sub(r"[^\w'\s]", ' ', text)
        return ' '.join(text.split())

    @staticmethod
    def get_search_words(clean_text: str) -> list:
        """
        Creates a sorted list of the words in cleaned text, which allows fast whole-word and word-prefix lookups.
        :param str clean_text: Text returned by clean_search_text()
        :return list: The sorted words of the text
        """
        words = [word.strip("'") for word in clean_text.split(' ')]
        return sorted(word for word in words if len(word) > 0)

    @staticmethod
    def match_search_words(sorted_words: list, term: str) -> int:
        """
        Checks a search term against a sorted list of a song's words.
        :param list sorted_words: The sorted words of a song's title or lyrics
        :param str term: The term to look for
        :return int: 2 if the term is a whole word, 1 if it is the beginning of a word, 0 if it is neither
        """
        if len(sorted_words) == 0:
            return 0
        index = bisect_left(sorted_words, term)
        if index >= len(sorted_words):
            return 0
        if sorted_words[index] == term:
            return 2
        if sorted_words[index].startswith(term):
            return 1
        return 0

    @staticmethod
    def score_song_match(song: dict, term: str) -> int:
        """
        Scores how well a song matches a single search term. A score of 0 means the song does not match the term at
        all, and song_search() then leaves the song out of the results.
        :param dict song: An entry from song_list_items
        :param str term: A single cleaned search term or quoted phrase
        :return int: How well the term matches the song
        """
        # phrases are only useful as an exact string of words in the title or lyrics
        if ' ' in term:
            if re.search(rf'\b{re.escape(term)}\b', song['clean_title']):
                return 120
            if re.search(rf'\b{re.escape(term)}\b', song['clean_lyrics']):
                return 45
            return 0

        title_match = MediaWidget.match_search_words(song['title_words'], term)
        if title_match == 2:
            return 100
        if title_match == 1 and len(term) > 1:
            return 80
        if len(term) > 2 and term in song['clean_title']:
            return 60

        # single character searches are too vague to look for in the lyrics
        if len(term) < 2:
            return 0

        lyrics_match = MediaWidget.match_search_words(song['lyrics_words'], term)
        if lyrics_match == 2:
            return 40
        if lyrics_match == 1 and len(term) > 2:
            return 25
        if len(term) > 2 and term in song['clean_lyrics']:
            return 10
        return 0

    def populate_song_list(self):
        """
        Method that uses the data contained in the song table of the database to fill the song widget's QTreeWidget
        with all of the songs.
        """
        self.song_list.clear()
        all_songs = get_all_songs(self.gui.main.database)
        all_folders = get_folders(self.gui.main.database, 'song')

        pixmap = QPixmap('resources/gui_icons/song_icon.svg')
        pixmap = pixmap.scaled(
            20,
            20,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )

        # first, create the folders the custom slides belong to
        folder_items = {}
        for folder in all_folders:
            folder_items[folder] = self.song_list.add_folder(name=folder, from_populate=True)

        # then, add the songs to the list widget, putting them under their folder, if applicable
        for song_data in all_songs:
            if self.gui.main.initial_startup:
                self.gui.main.update_status_signal.emit(f'Loading Songs - {song_data["title"]}', 'info')

            if not 'folder' in song_data.keys() or song_data['folder'].strip() == '':
                self.song_list.add_item(song_data['title'], song_data, item_pixmap=pixmap)
            else:
                self.song_list.add_item(
                    song_data['title'],
                    song_data,
                    item_pixmap=pixmap,
                    item_parent=folder_items[song_data['folder']]
                )
        thread = Thread(target=self.build_song_search_index)
        thread.start()

    def parse_all_songs(self):
        self.gui.status_signal.emit('show_widget', '')
        self.gui.status_signal.emit('set_text', 'Parsing Songs...')
        self.gui.status_signal.emit('start_movie', '')

        pixmap = QPixmap('resources/gui_icons/song_icon.svg')
        pixmap = pixmap.scaled(
            20,
            20,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )

        iterator = QTreeWidgetItemIterator(self.song_list)
        while iterator.value():
            item = iterator.value()
            song_data = item.data(0, Qt.ItemDataRole.UserRole).copy()
            if not song_data['type'] == 'folder':
                song_data['parsed_text'] = parse_song_data(self.gui.display_widget, self.gui.main.settings, song_data)
                item.setData(0, Qt.ItemDataRole.UserRole, song_data)
                self.song_list.change_icon_pixmap_signal.emit(iterator.value(), pixmap)
            iterator += 1

        self.gui.status_signal.emit('set_text', 'Song Parsing Finished.')
        self.gui.status_signal.emit('stop_movie', '')
        self.gui.parse_finished_signal.emit()

    def build_song_search_index(self):
        """
        Builds the data song_search() uses for every song in the song widget's QTreeWidget. Titles and lyrics are
        cleaned once here so that searching doesn't have to redo that work on every keystroke.
        """
        song_list_items = []

        def add_song(song_data: dict):
            clean_title = self.clean_search_text(song_data.get('title', ''))
            clean_lyrics = self.clean_search_text(song_data.get('text', ''))
            song_list_items.append({
                'title': song_data.get('title', ''),
                'clean_title': clean_title,
                'clean_lyrics': clean_lyrics,
                'title_words': self.get_search_words(clean_title),
                'lyrics_words': self.get_search_words(clean_lyrics)
            })

        for i in range(self.song_list.topLevelItemCount()):
            item = self.song_list.topLevelItem(i)
            if item.data(0, Qt.ItemDataRole.UserRole)['type'] == 'folder':
                for j in range(item.childCount()):
                    add_song(item.child(j).data(0, Qt.ItemDataRole.UserRole))
            else:
                add_song(item.data(0, Qt.ItemDataRole.UserRole))

        self.song_list_items = song_list_items

    def populate_custom_list(self):
        """
        Method that uses the data contained in the custom slide table of the database to create QTreeWidgetItems in the
        custom slide widget's QTreeWidget.
        """
        self.custom_list.clear()
        slides = get_all_custom_slides(self.gui.main.database)
        all_folders = get_folders(self.gui.main.database, 'custom')

        pixmap = QPixmap('resources/gui_icons/custom_slide_icon.svg')
        pixmap = pixmap.scaled(
            20,
            20,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )

        # first, create the folders the custom slides belong to
        folder_items = {}
        for folder in all_folders:
            folder_items[folder] = self.custom_list.add_folder(name=folder, from_populate=True)

        # then, add the custom slides, putting them under their folder, if applicable
        for data in slides:
            data['use_footer'] = False

            if not 'folder' in data.keys() or data['folder'].strip() == '':
                self.custom_list.add_item(data['title'], data, item_pixmap=pixmap)
            else:
                self.custom_list.add_item(
                    data['title'],
                    data,
                    item_pixmap=pixmap,
                    item_parent=folder_items[data['folder']]
                )

    def populate_image_list(self):
        """
        Method that uses the data contained in the image table of the database to create QTreeWidgetItems in the
        image widget's QTreeWidget.
        """
        self.image_list.clear()
        all_images = get_all_images(self.gui.main.database)
        all_folders = get_folders(self.gui.main.database, 'images')

        # first, create the folders the image slides belong to
        folder_items = {}
        for folder in all_folders:
            folder_items[folder] = self.image_list.add_folder(name=folder, from_populate=True)

        # then, add the image slides, putting them under their folder, if applicable
        for data in all_images:
            if self.gui.main.initial_startup:
                self.gui.main.update_status_signal.emit(f'Loading Images - {data["title"]}', 'info')

            data['use_footer'] = False
            pixmap = data['background'].scaledToHeight(20, Qt.TransformationMode.SmoothTransformation)

            if not 'folder' in data.keys() or data['folder'].strip() == '':
                self.image_list.add_item(data['title'], data, item_pixmap=pixmap)
            else:
                self.image_list.add_item(
                    data['title'],
                    data,
                    item_pixmap=pixmap,
                    item_parent=folder_items[data['folder']]
                )

    def populate_video_list(self):
        """
        Method that polls the files contained in the video subdirectory of the data directory to create QListWidgetItems
        in the video widget's QListWidget.
        """
        self.video_list.clear()
        all_videos = get_all_videos(self.gui.main.database)
        all_folders = get_folders(self.gui.main.database, 'videos')

        # first, create the folders the image slides belong to
        folder_items = {}
        for folder in all_folders:
            folder_items[folder] = self.video_list.add_folder(name=folder, from_populate=True)

        # then, add the image slides, putting them under their folder, if applicable
        for data in all_videos:
            if self.gui.main.initial_startup:
                self.gui.main.update_status_signal.emit(f'Loading Videos - {data["title"]}', 'info')

            pixmap = data['background'].scaledToHeight(20, Qt.TransformationMode.SmoothTransformation)

            if not 'folder' in data.keys() or data['folder'].strip() == '':
                self.video_list.add_item(data['title'], data, item_pixmap=pixmap)
            else:
                self.video_list.add_item(
                    data['title'],
                    data,
                    item_pixmap=pixmap,
                    item_parent=folder_items[data['folder']]
                )

    def populate_web_list(self):
        """
        Method that uses the data contained in the web table of the database to create QListWidgetItems in the
        web widget's QListWidget.
        """
        self.web_list.clear()
        all_web = get_all_web(self.gui.main.database)
        all_folders = get_folders(self.gui.main.database, 'web')

        # first, create the folders the image slides belong to
        folder_items = {}
        for folder in all_folders:
            folder_items[folder] = self.web_list.add_folder(name=folder, from_populate=True)

        # then, add the image slides, putting them under their folder, if applicable
        for data in all_web:
            if self.gui.main.initial_startup:
                self.gui.main.update_status_signal.emit(f'Loading Websites - {data["title"]}', 'info')

            pixmap = QPixmap('resources/gui_icons/web_icon.svg')
            pixmap = pixmap.scaledToHeight(20, Qt.TransformationMode.SmoothTransformation)

            if not 'folder' in data.keys() or data['folder'].strip() == '':
                self.web_list.add_item(data['title'], data, item_pixmap=pixmap)
            else:
                self.web_list.add_item(
                    data['title'],
                    data,
                    item_pixmap=pixmap,
                    item_parent=folder_items[data['folder']]
                )

    def get_bibles(self):
        """
        Method that polls the files contained in the bibles subdirectory of the data directory and returns file names
        ending in .xml
        :return list of str bibles: The string paths of the bible files
        """
        bibles = []

        try:
            for file in os.listdir(self.gui.main.data_dir + '/bibles'):
                if file.split('.')[1] == 'xml':
                    tree = ElementTree.parse(self.gui.main.data_dir + '/bibles/' + file)
                    root = tree.getroot()
                    bibles.append([self.gui.main.data_dir + '/bibles/' + file, root.attrib['biblename']])
            return bibles
        except Exception:
            self.gui.main.error_log()
            return -1

    def get_scripture(self):
        """
        Method that retrieves the text in the bible widget's bible_search_line_edit and runs it through GetScripture,
        placing the results in the scripture_text_edit of the bible widget.
        """
        passages = None
        self.formatted_reference = False
        text = self.bible_search_line_edit.text()

        # if the current changes means that the line edit is empty, also clear the scripture text edit
        if text == '':
            self.scripture_text_edit.clear()
            self.formatted_reference = None
            return

        # create an instance of GetScripture if one doesn't already exist
        if not self.gui.main.get_scripture:
            self.gui.main.get_scripture = GetScripture(self.gui.main)

        self.scripture_text_edit.clear()
        # self.gui.main.get_scripture.get_passag(text) will return either:
        # [
        #   'book name',
        #   [
        #       ['first verse number', 'first verse text without number'],
        #       ['second verse number', 'second verse text without number'],
        #       ...
        #   ]
        # ]
        # or [-1, 'error message']
        self.passages = self.gui.main.get_scripture.get_passage(text)

        if self.passages and not self.passages[0] == -1:
            self.formatted_reference = ''
            reference_split = self.bible_search_line_edit.text().split(' ')

            for i in range(len(reference_split)):
                if '-' in reference_split[i]:
                    self.formatted_reference = self.passages[0] + ' ' + reference_split[i]

            if not self.formatted_reference:
                self.formatted_reference = self.passages[0] + ' ' + reference_split[1]

            scripture = ''
            for passage in self.passages[1]:
                scripture += ' '.join(passage) + ' '

            self.scripture_text_edit.setText(scripture.strip())
            self.scripture_text_edited = False

    def text_edited(self):
        self.scripture_text_edited = True

    def change_bible(self):
        """
        Method to change the guiElements's default_bible variable to the currently selected bible in the bible widget's
        bible_selector_combobox. Re-calls get_scripture() if there is text in the bible_search_line_edit.
        """
        self.gui.main.get_scripture = None
        self.gui.main.settings['default_bible'] = self.bible_selector_combobox.itemData(
            self.bible_selector_combobox.currentIndex(), Qt.ItemDataRole.UserRole)
        if len(self.bible_search_line_edit.text()) > 0:
            self.get_scripture()

        bible_in_oos = False
        for i in range(self.gui.oos_widget.oos_list_widget.count()):
            item = self.gui.oos_widget.oos_list_widget.item(i)
            data = item.data(Qt.ItemDataRole.UserRole)
            if data['type'] == 'bible':
                bible_in_oos = True
                break

        if bible_in_oos:
            result = QMessageBox.question(
                self.gui.main_window,
                'Update Order of Service',
                'There are bible passages in the order of service. Update their text to this bible version?',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )

            if result == QMessageBox.StandardButton.Yes:
                for i in range(self.gui.oos_widget.oos_list_widget.count()):
                    item = self.gui.oos_widget.oos_list_widget.item(i)
                    data = item.data(Qt.ItemDataRole.UserRole)

                    if data['type'] == 'bible':
                        reference = data['title']
                        data['text'] = self.gui.main.get_scripture.get_passage(reference)[1]
                        data['author'] = self.bible_selector_combobox.currentText()
                        item.setData(Qt.ItemDataRole.UserRole, data)

    def set_default_bible(self):
        """
        Method that changes the default bible saved in the settings.
        """
        name = self.bible_selector_combobox.currentText()
        response = QMessageBox.question(
            self.gui.main_window,
            f'Set {name} as Default',
            f'Set {name} as your default bible?',
            QMessageBox.StandardButton.Yes,
            QMessageBox.StandardButton.No
        )

        if response == QMessageBox.StandardButton.Yes:
            self.gui.main.settings['default_bible'] = self.bible_selector_combobox.itemData(
                self.bible_selector_combobox.currentIndex(), Qt.ItemDataRole.UserRole)
            self.gui.main.save_settings()

    def send_scripture_to_live(self):
        """
        Method to send the scripture passage contained in the bible widget's scripture_text_edit directly to
        live without adding it to the order of service.
        """
        if self.formatted_reference:
            reference = self.formatted_reference
            version = self.bible_selector_combobox.currentText()

            item = QListWidgetItem()
            slide_data = declarations.SLIDE_DATA_DEFAULTS.copy()
            slide_data['type'] = 'bible'
            slide_data['title'] = reference
            slide_data['text'] = self.passages[1]
            slide_data['parsed_text'] = parsers.parse_scripture_by_verse(self.gui, self.passages[1])
            slide_data['author'] = version
            item.setData(Qt.ItemDataRole.UserRole, slide_data)

            self.gui.send_to_preview(item)
            self.gui.preview_widget.slide_list.setCurrentRow(0)
            self.gui.send_to_live()

            self.formatted_reference = None

    def add_item(self, slide_type: str):
        """
        Method to create an instance of EditWidget.
        :param str slide_type: Whether the type to be added is a 'song' or a 'custom' slide
        """
        song_data = SLIDE_DATA_DEFAULTS.copy()
        song_data['type'] = slide_type
        EditWidget(self.gui, song_data, slide_type)

    def send_to_live(self):
        self.gui.preview_widget.slide_list.setCurrentRow(0)
        self.gui.send_to_live()

    def add_image(self):
        """
        Method that creates a QFileDialog for the user to add an image to the program's database. Copies that
        image file to the data directory, reindexes the images in the database, and reloads the image widget's
        QListWidget.
        """
        result = QFileDialog.getOpenFileName(
            self.gui.main_window,
            'Choose Image',
            os.path.expanduser('~') + '/Pictures',
            'Image Files (*.jpg *.png *.svg)'
        )
        if len(result[0]) > 0:
            try:
                # first, copy the user's file to the ProjectOn data/images folder
                simple_splash = SimpleSplash(self.gui, 'Importing image, please wait...')

                file_name_split = result[0].split('/')
                file_name = file_name_split[len(file_name_split) - 1]
                shutil.copy(result[0], self.gui.main.image_dir + '/' + file_name)

                # create the thumbnail and data for saving to the database
                pixmap = QPixmap(self.gui.main.image_dir + '/' + file_name)
                pixmap = pixmap.scaled(
                    96,
                    54,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )

                data = SLIDE_DATA_DEFAULTS.copy()
                data['type'] = 'image'
                data['title'] = file_name
                data['background'] = pixmap
                data['folder'] = ''
                save_image(self.gui.main.database, data)

                # create the new image item in the image_list
                pixmap = data['background'].scaledToHeight(20, Qt.TransformationMode.SmoothTransformation)
                item = self.image_list.add_item(data['title'], data, item_pixmap=pixmap)
                self.image_list.setCurrentItem(item)
                self.image_list.scrollToItem(item)

                simple_splash.widget.deleteLater()
            except Exception:
                self.gui.main.error_log()

    def delete_image(self):
        """
        Method to remove an image from the program's database and data directory. Creates a QMessageBox to
        ask for confirmation, then deletes the file from the data directory and reindexes the images in the database.
        """
        file_name = self.image_list.currentItem().data(0, Qt.ItemDataRole.UserRole)['file_name']
        response = QMessageBox.question(
            self.gui.main_window,
            'Really Delete',
            'Remove ' + file_name.split('.')[0] + ' from ProjectOn?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel
        )

        if response == QMessageBox.StandardButton.Yes:
            simple_splash = SimpleSplash(self.gui, 'Removing image, please wait...')

            try:
                os.remove(self.gui.main.image_dir + '/' + file_name)
            except FileNotFoundError:
                QMessageBox.information(
                    self.gui.main_window,
                    'Not Found',
                    'File not found. Reindexing images.',
                    QMessageBox.StandardButton.Ok
                )

            from core.runnables import IndexImages
            ii = IndexImages(self.gui.main, 'images')
            self.gui.main.thread_pool.start(ii)
            self.gui.main.thread_pool.waitForDone()
            self.populate_image_list()
            self.image_list.update()

            simple_splash.widget.deleteLater()

    def add_web(self):
        """
        Method to add a web item to the web widget's QListWidget.
        """
        web_dialog = QDialog()
        web_layout = QVBoxLayout()
        web_dialog.setLayout(web_layout)

        title_widget = QWidget()
        title_layout = QHBoxLayout()
        title_widget.setLayout(title_layout)
        web_layout.addWidget(title_widget)

        title_label = QLabel('Title:')
        title_label.setFont(self.gui.standard_font)
        title_layout.addWidget(title_label)

        title_line_edit = QLineEdit()
        title_line_edit.setFont(self.gui.standard_font)
        title_layout.addWidget(title_line_edit)

        url_widget = QWidget()
        url_layout = QHBoxLayout()
        url_widget.setLayout(url_layout)
        web_layout.addWidget(url_widget)

        url_label = QLabel('Website Address:')
        url_label.setFont(self.gui.standard_font)
        url_layout.addWidget(url_label)

        url_line_edit = QLineEdit()
        url_line_edit.setFont(self.gui.standard_font)
        url_layout.addWidget(url_line_edit)

        button_widget = QWidget()
        button_layout = QHBoxLayout()
        button_widget.setLayout(button_layout)
        web_layout.addWidget(button_widget)

        ok_button = QPushButton('Add')
        ok_button.clicked.connect(lambda: web_dialog.done(0))
        ok_button.setFont(self.gui.standard_font)
        button_layout.addStretch()
        button_layout.addWidget(ok_button)
        button_layout.addSpacing(20)

        cancel_button = QPushButton('Cancel')
        cancel_button.clicked.connect(lambda: web_dialog.done(1))
        cancel_button.setFont(self.gui.standard_font)
        button_layout.addWidget(cancel_button)
        button_layout.addStretch()

        result = web_dialog.exec()
        if result == 0:
            title = title_line_edit.text().strip()
            url = url_line_edit.text().strip()
            self.save_web(title, url)

    def save_web(self, title: str, url: str, old_title: str | None = None):
        message = None
        if len(title) == 0:
            message = 'Title is required to save a web item. Please try again.'
        elif len(url) == 0:
            message = 'URL is required to save a web item. Please try again.'
        if message:
            QMessageBox.information(
                self.gui.main_window,
                'Info Missing',
                message
            )
            return

        data = SLIDE_DATA_DEFAULTS.copy()
        data['type'] = 'web'
        data['title'] = title
        data['url'] = url
        if old_title:
            save_web_item(self.gui.main.database, data, old_title)
        else:
            save_web_item(self.gui.main.database, data)
        self.populate_web_list()

    def add_video(self):
        """
        Method to add a video to the video widget's QListWidget and the video table of the database. Creates a
        QFileDialog to ask for the video file then copies that file to the data directory, pulls still frames from
        the video, asks the user to choose a frame as a thumbnail, then reloads the QListWidget of the video widget.
        """
        result = QFileDialog.getOpenFileName(
            self.gui.main_window,
            'Choose Video to Import',
            os.path.expanduser('~') + '/Videos',
            'Video Files (*.mp4 *.avi *.wmv *.mkv *.mov)'
        )

        if len(result[0]) > 0:
            wait_widget = SimpleSplash(self.gui, 'Importing video, please wait...', subtitle=True, progress=True)

            def show_progress(percent_done):
                wait_widget.progress_bar.setValue(percent_done)
                self.gui.main.app.processEvents()

            file_name_split = result[0].split('/')
            file_name = file_name_split[len(file_name_split) - 1]
            wait_widget.subtitle_label.setText(f'Importing {file_name}')
            self.gui.main.copy_file_with_progress(
                result[0], self.gui.main.video_dir + '/' + file_name, callback=show_progress)

            try:
                wait_widget.subtitle_label.setText('Processing video')
                wait_widget.progress_bar.setValue(0)
                wait_widget.progress_bar.setRange(0, 500)
                wait_widget.widget.adjustSize()
                QApplication.processEvents()
                import cv2
                cap = cv2.VideoCapture(self.gui.main.video_dir + '/' + file_name)
                iteration = 0
                wait_widget.subtitle_label.setText('Getting thumbnails')
                QApplication.processEvents()

                thumbnail_pixmaps = []
                while True:
                    wait_widget.progress_bar.setValue(iteration)
                    QApplication.processEvents()
                    result, frame = cap.read()
                    if iteration % 100 == 0:
                        if result:
                            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                            height, width, channels = rgb_frame.shape
                            bytes_per_line = channels * width
                            q_image = QImage(
                                rgb_frame.data,
                                width,
                                height,
                                bytes_per_line,
                                QImage.Format.Format_RGB888
                            )
                            pixmap = QPixmap.fromImage(q_image).copy()
                            thumbnail_pixmaps.append(pixmap)
                        else:
                            break
                    iteration += 1
                    if iteration > 500:
                        break
                cap.release()
                cv2.destroyAllWindows()

                thumbnail_widget = QDialog()
                thumbnail_layout = QVBoxLayout()
                thumbnail_widget.setLayout(thumbnail_layout)

                label = QLabel('Choose a thumbnail to go with this video:')
                label.setFont(self.gui.list_title_font)
                thumbnail_layout.addWidget(label)

                thumbnail_list = QListWidget()
                thumbnail_list.setObjectName('thumbnail_list')
                thumbnail_list.currentItem()
                thumbnail_list.itemClicked.connect(
                    lambda: self.complete_video_import(
                        file_name,
                        thumbnail_list.currentItem().data(Qt.ItemDataRole.UserRole),
                        thumbnail_widget
                    )
                )
                thumbnail_layout.addWidget(thumbnail_list)

                counter = 0
                for pixmap in thumbnail_pixmaps:
                    scaled_pixmap = pixmap.scaled(
                        96,
                        54,
                        Qt.AspectRatioMode.IgnoreAspectRatio,
                        Qt.TransformationMode.SmoothTransformation
                    )

                    widget = StandardItemWidget(
                        self.gui, f'Frame {counter * 100}', '', scaled_pixmap)

                    item = QListWidgetItem()
                    item.setData(Qt.ItemDataRole.UserRole, pixmap)
                    item.setSizeHint(widget.sizeHint())
                    thumbnail_list.addItem(item)
                    thumbnail_list.setItemWidget(item, widget)

                    counter += 1

                wait_widget.widget.deleteLater()
                thumbnail_widget.exec()

                for file in os.listdir(os.path.expanduser("~/AppData/Roaming/ProjectOn")):
                    if file.startswith('thumbnail'):
                        os.remove(os.path.expanduser("~/AppData/Roaming/ProjectOn") + '/' + file)

            except Exception:
                self.gui.main.error_log()

    def complete_video_import(self, title: str, pixmap: QPixmap, dialog: QFileDialog):
        """
        Method to copy the user's video file and its thumbnail image file to the video subdirectory of the data
        directory, then repopulate the video widget's QListWidget. Provides a QMessageBox to confirm that the
        import has completed successfully.
        :param str video_file: The path to the video file
        :param image_file: The path to the thumbnail image file
        :param dialog: The currently showing thumbnail dialog
        :return:
        """

        data = SLIDE_DATA_DEFAULTS.copy()
        data['type'] = 'video'
        data['title'] = title
        data['background'] = pixmap
        data['file_name'] = title
        pixmap_icon = data['background'].scaledToHeight(20, Qt.TransformationMode.SmoothTransformation)

        self.video_list.add_item(title, data, item_pixmap=pixmap_icon)
        save_video(self.gui.main.database, data)

        QMessageBox.information(
            self.gui.main_window,
            'Video Imported',
            'Video has been successfully imported.',
            QMessageBox.StandardButton.Ok
        )
        dialog.done(0)

    def add_song_to_service(self, item: QTreeWidgetItem | None = None, row: int | None = None):
        """
        Method to add a song QListWidgetItem to the order of service's QListWidget
        :param QListWidgetItem item: Optional: a specific song item
        :param int row: Optional: a specific row of the song widget's QListWidget
        """
        if item:
            data = item.data(0, Qt.ItemDataRole.UserRole)
            item = QListWidgetItem(data['title'])
            item.setData(Qt.ItemDataRole.UserRole, data)
        elif self.song_list.currentItem():
            data = self.song_list.currentItem().data(0, Qt.ItemDataRole.UserRole).copy()
            item = QListWidgetItem(data['title'])
            item.setData(Qt.ItemDataRole.UserRole, data)
        else:
            return

        # Create a thumbnail of either the global song background or the custom background associated with this song
        if (not data['background']
                or data['background'] is False
                or data['background'] == 'global_song'):
            pixmap = self.gui.global_song_background_pixmap
            pixmap = pixmap.scaled(50, 27, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        elif data['background'] == 'global_bible':
            pixmap = self.gui.global_bible_background_pixmap
            pixmap = pixmap.scaled(50, 27, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        elif 'rgb(' in data['background']:
            pixmap = QPixmap(50, 27)
            painter = QPainter(pixmap)
            rgb = data['background'].replace('rgb(', '')
            rgb = rgb.replace(')', '')
            rgb_split = rgb.split(',')
            brush = QBrush(QColor.fromRgb(
                int(rgb_split[0].strip()), int(rgb_split[1].strip()), int(rgb_split[2].strip())))
            painter.setBrush(brush)
            painter.fillRect(pixmap.rect(), brush)
            painter.end()
        else:
            pixmap = QPixmap(self.gui.main.background_dir + '/' + data['background'])
            pixmap = pixmap.scaled(50, 27, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)

        widget = StandardItemWidget(self.gui, data['title'], 'Song', pixmap)

        item.setSizeHint(widget.sizeHint())
        if row:
            self.gui.oos_widget.oos_list_widget.insertItem(row, item)
        else:
            self.gui.oos_widget.oos_list_widget.addItem(item)
        self.gui.oos_widget.oos_list_widget.setItemWidget(item, widget)
        self.gui.oos_widget.oos_list_widget.scrollToItem(item)
        self.gui.oos_widget.oos_list_widget.setCurrentItem(item)
        self.gui.changes = True

    def add_scripture_to_service(self, reference: str | None = None) -> None:
        """
        Method to add the scripture passage contained in the bible widget's scripture_text_edit to the order of
        service's QListWidget
        :return: None
        """
        if not self.formatted_reference and reference is None:
            return

        if type(reference) is str:
            if not self.gui.main.get_scripture:
                self.gui.main.get_scripture = GetScripture(self.gui.main)
            passages = self.gui.main.get_scripture.get_passage(reference)[1]
        else:
            scripture_text = self.scripture_text_edit.toPlainText()
            passages = split_scripture_string(scripture_text)
            if len(passages) == 0:
                return
            reference = self.formatted_reference

        version = self.bible_selector_combobox.currentText()

        item = QListWidgetItem()
        slide_data = declarations.SLIDE_DATA_DEFAULTS.copy()
        if self.scripture_text_edited:
            slide_data['type'] = 'custom_bible'
        else:
            slide_data['type'] = 'bible'

        slide_data['title'] = reference
        slide_data['text'] = passages
        slide_data['author'] = version
        item.setData(Qt.ItemDataRole.UserRole, slide_data)

        label_pixmap = self.gui.global_bible_background_pixmap.scaled(
            50, 27, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        if self.scripture_text_edited:
            widget = StandardItemWidget(self.gui, reference, 'Scripture (edited)', label_pixmap)
        else:
            widget = StandardItemWidget(self.gui, reference, 'Scripture', label_pixmap)
        item.setSizeHint(widget.sizeHint())

        self.gui.oos_widget.oos_list_widget.addItem(item)
        self.gui.oos_widget.oos_list_widget.setItemWidget(item, widget)
        self.gui.oos_widget.oos_list_widget.scrollToItem(item)
        self.gui.oos_widget.oos_list_widget.setCurrentItem(item)

        self.gui.changes = True

    def add_custom_to_service(self, item: QTreeWidgetItem | None = None, row: int | None = None):
        """
        Method to add a custom slide QListWidgetItem to the order of service's QListWidget
        :param QListWidgetItem item: Optional: a specific custom slide item
        :param int row: Optional: a specific row of the custom slide widget's QListWidget
        """
        if item:
            data = item.data(0, Qt.ItemDataRole.UserRole)
            item = QListWidgetItem(data['title'])
            item.setData(Qt.ItemDataRole.UserRole, data)
        elif self.custom_list.currentItem():
            data = self.custom_list.currentItem().data(0, Qt.ItemDataRole.UserRole)
            item = QListWidgetItem(data['title'])
            item.setData(Qt.ItemDataRole.UserRole, data)
        else:
            return

        if data['override_global'] == 'False' or not data['background']:
            pixmap = self.gui.global_bible_background_pixmap
            pixmap = pixmap.scaled(50, 27, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        elif data['background'] == 'global_song':
            pixmap = self.gui.global_song_background_pixmap
            pixmap = pixmap.scaled(50, 27, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        elif data['background'] == 'global_bible':
            pixmap = self.gui.global_bible_background_pixmap
            pixmap = pixmap.scaled(50, 27, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        elif 'rgb(' in data['background']:
            pixmap = QPixmap(50, 27)
            painter = QPainter(pixmap)
            brush = QBrush(QColor(data['background']))
            painter.fillRect(pixmap.rect(), brush)
            painter.end()
        else:
            pixmap = QPixmap(self.gui.main.background_dir + '/' + data['background'])
            pixmap = pixmap.scaled(50, 27, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)

        widget = StandardItemWidget(self.gui, data['title'], 'Custom Slide', pixmap)

        item.setSizeHint(widget.sizeHint())
        if row:
            self.gui.oos_widget.oos_list_widget.insertItem(row, item)
        else:
            self.gui.oos_widget.oos_list_widget.addItem(item)

        self.gui.oos_widget.oos_list_widget.setItemWidget(item, widget)
        self.gui.oos_widget.oos_list_widget.scrollToItem(item)
        self.gui.oos_widget.oos_list_widget.setCurrentItem(item)
        self.gui.changes = True

    def add_image_to_service(self, item: QTreeWidgetItem | None = None, row: int | None = None):
        """
        Method to add an image QListWidgetItem to the order of service's QListWidget
        :param QListWidgetItem item: Optional: a specific image item
        :param int row: Optional: a specific row of the image widget's QListWidget
        """
        if item:
            data = item.data(0, Qt.ItemDataRole.UserRole)
            item = QListWidgetItem(data['title'])
            item.setData(Qt.ItemDataRole.UserRole, data)
        elif self.image_list.currentItem():
            data = self.image_list.currentItem().data(0, Qt.ItemDataRole.UserRole)
            item = QListWidgetItem(data['title'])
            item.setData(Qt.ItemDataRole.UserRole, data)
        else:
            return

        pixmap = data['background']
        pixmap = pixmap.scaled(50, 27, Qt.AspectRatioMode.IgnoreAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
        widget = StandardItemWidget(self.gui, data['title'], 'Image', pixmap)

        item.setSizeHint(widget.sizeHint())
        if row:
            self.gui.oos_widget.oos_list_widget.insertItem(row, item)
        else:
            self.gui.oos_widget.oos_list_widget.addItem(item)

        self.gui.oos_widget.oos_list_widget.setItemWidget(item, widget)
        self.gui.oos_widget.oos_list_widget.scrollToItem(item)
        self.gui.oos_widget.oos_list_widget.setCurrentItem(item)
        self.gui.changes = True

    def add_video_to_service(self, item: QTreeWidgetItem | None = None, row: int | None = None):
        """
        Method to add a video QListWidgetItem to the order of service's QListWidget
        :param QListWidgetItem item: Optional: a specific video item
        :param int row: Optional: a specific row of the video widget's QListWidget
        """
        if item:
            data = item.data(0, Qt.ItemDataRole.UserRole)
            item = QListWidgetItem(data['title'])
            item.setData(Qt.ItemDataRole.UserRole, data)
        elif self.video_list.currentItem():
            data = self.video_list.currentItem().data(0, Qt.ItemDataRole.UserRole)
            item = QListWidgetItem(data['title'])
            item.setData(Qt.ItemDataRole.UserRole, data)
        else:
            return

        pixmap = QPixmap(
            self.gui.main.video_dir + '/' + data['file_name'].split('.')[0] + '.jpg')
        pixmap = pixmap.scaled(50, 27, Qt.AspectRatioMode.IgnoreAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)

        widget = StandardItemWidget(
            self.gui, data['title'].split('.')[0], 'Video', pixmap)

        item.setSizeHint(widget.sizeHint())
        if row:
            self.gui.oos_widget.oos_list_widget.insertItem(row, item)
        else:
            self.gui.oos_widget.oos_list_widget.addItem(item)

        self.gui.oos_widget.oos_list_widget.setItemWidget(item, widget)
        self.gui.oos_widget.oos_list_widget.scrollToItem(item)
        self.gui.oos_widget.oos_list_widget.setCurrentItem(item)
        self.gui.changes = True

    def add_web_to_service(self, item: QTreeWidgetItem | None = None, row: int | None = None):
        """
        Method to add a web QListWidgetItem to the order of service's QListWidget
        :param QListWidgetItem item: Optional: a specific web item
        :param int row: Optional: a specific row of the web widget's QListWidget
        """
        if item:
            data = item.data(0, Qt.ItemDataRole.UserRole)
            item = QListWidgetItem(data['title'])
            item.setData(Qt.ItemDataRole.UserRole, data)
        elif self.web_list.currentItem():
            data = self.web_list.currentItem().data(0, Qt.ItemDataRole.UserRole)
            item = QListWidgetItem(data['title'])
            item.setData(Qt.ItemDataRole.UserRole, data)
        else:
            return

        pixmap = QPixmap(50, 27)
        pixmap.fill(QColor(255, 255, 255, 50))
        icon = QPixmap('resources/gui_icons/web_icon.svg')
        icon = icon.scaledToHeight(20, Qt.TransformationMode.SmoothTransformation)
        painter = QPainter(pixmap)
        icon_loc = QPoint(
            int(pixmap.width() / 2 - icon.width() / 2),
            int(pixmap.height() / 2 - icon.height() / 2)
        )
        painter.drawPixmap(icon_loc, icon)
        painter.end()

        widget = StandardItemWidget(
            self.gui, data['title'], data['url'], pixmap)

        item.setSizeHint(widget.sizeHint())
        if row:
            self.gui.oos_widget.oos_list_widget.insertItem(row, item)
        else:
            self.gui.oos_widget.oos_list_widget.addItem(item)

        self.gui.oos_widget.oos_list_widget.setItemWidget(item, widget)
        self.gui.oos_widget.oos_list_widget.scrollToItem(item)
        self.gui.oos_widget.oos_list_widget.setCurrentItem(item)
        self.gui.changes = True