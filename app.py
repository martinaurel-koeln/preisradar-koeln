
from uuid import uuid4
from threading import Thread
from statistics import median
import time
import requests
from threading import Lock
from contextlib import contextmanager
from functools import lru_cache
import socket
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib
import io
import json
import math
import re
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from html import escape, unescape
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import streamlit as st
from pypdf import PdfReader

DB = Path(__file__).with_name("preise.db")
RADIUS = 5

# Mittelwerte der Adresskoordinaten, Stadt Köln, DL-DE-Zero 2.0
PLZ = {
    "50667": (50.938454, 6.953597),
    "50668": (50.948683, 6.959179),
    "50670": (50.949092, 6.951252),
    "50672": (50.940632, 6.939105),
    "50674": (50.932228, 6.936519),
    "50676": (50.931514, 6.950272),
    "50677": (50.921724, 6.951856),
    "50678": (50.923463, 6.960794),
    "50679": (50.934777, 6.976994),
    "50733": (50.963904, 6.952985),
    "50735": (50.978402, 6.964736),
    "50737": (50.990256, 6.932651),
    "50739": (50.978539, 6.927288),
    "50765": (51.020102, 6.872816),
    "50767": (51.003590, 6.886501),
    "50769": (51.044767, 6.887140),
    "50823": (50.949788, 6.923391),
    "50825": (50.956774, 6.913951),
    "50827": (50.965534, 6.900506),
    "50829": (50.968310, 6.875452),
    "50858": (50.933638, 6.853379),
    "50859": (50.954438, 6.831137),
    "50931": (50.930692, 6.916348),
    "50933": (50.941673, 6.881366),
    "50935": (50.921332, 6.905225),
    "50937": (50.917502, 6.922083),
    "50939": (50.911176, 6.927532),
    "50968": (50.903751, 6.963726),
    "50969": (50.907776, 6.941096),
    "50996": (50.885054, 6.992459),
    "50997": (50.865876, 6.952075),
    "50999": (50.871597, 7.014492),
    "51061": (50.988192, 7.015287),
    "51063": (50.968483, 7.005401),
    "51065": (50.955714, 7.010925),
    "51067": (50.967745, 7.043105),
    "51069": (50.983051, 7.063367),
    "51103": (50.940771, 7.012841),
    "51105": (50.921317, 6.995402),
    "51107": (50.924893, 7.063830),
    "51109": (50.942860, 7.063877),
    "51143": (50.865182, 7.039047),
    "51145": (50.885434, 7.077971),
    "51147": (50.860155, 7.096493),
    "51149": (50.899985, 7.041324),
}

# ALDI: © OpenStreetMap-Mitwirkende, Knoten 345724552
# Übrige Koordinaten von den jeweiligen Filialseiten
ZICK = ("EDEKA", "Dürener Straße 199–203", "50931", 50.93, 6.9139791)
ROMANO = ("EDEKA", "Berrenrather Straße 339", "50937", 50.91659, 6.92367)
R132 = ("REWE", "Dürener Straße 132", "50931", 50.93097, 6.91755)
STAMM = [
    ("Lidl", "Zülpicher Straße 297", "50937", 50.9221, 6.9215),
    ("ALDI SÜD", "Sülzburgstraße 44–46", "50937", 50.916221, 6.926412),
    ("REWE", "Dürener Straße 246–248", "50931", 50.92747, 6.90945),
    ("Netto", "Lindenthalgürtel 69", "50935", 50.9251437, 6.9106783),
    ZICK,
    ("Kaufland", "Thebäerstraße 9", "50823", 50.9466244, 6.9216563),
]

# Weitere Standorte aus OpenStreetMap (ODbL), REWE und Stadt Köln.
# https://www.openstreetmap.org/copyright
FILIALEN = STAMM + [
    ROMANO,
    R132,
    ("ALDI SÜD", "Ackerstraße 92-94", "51065", 50.959577, 7.017209),
    ("ALDI SÜD", "Am Feldrain 38", "50999", 50.871675, 7.013418),
    ("ALDI SÜD", "Bergisch Gladbacher Straße 634", "51067", 50.971058, 7.050428),
    ("ALDI SÜD", "Berrischstraße 85", "50769", 51.049702, 6.852566),
    ("ALDI SÜD", "Boltensternstraße 337", "50735", 50.978043, 6.970615),
    ("ALDI SÜD", "Brühler Landstraße 401", "50997", 50.862241, 6.928135),
    ("ALDI SÜD", "Clevischer Ring 94", "51063", 50.967707, 7.007284),
    ("ALDI SÜD", "Dürener Straße 56-60", "50931", 50.93277, 6.923623),
    ("ALDI SÜD", "Düsseldorfer Straße 336", "51061", 50.988703, 7.001695),
    ("ALDI SÜD", "Emmy-Noether-Straße 10", "50858", 50.918096, 6.85007),
    ("ALDI SÜD", "Frankfurter Straße 19", "51065", 50.960954, 7.006561),
    ("ALDI SÜD", "Gremberger Straße 151", "51105", 50.927894, 7.006086),
    ("ALDI SÜD", "Grüner Weg 2", "50825", 50.948597, 6.911816),
    ("ALDI SÜD", "Hauptstraße 106", "50996", 50.892562, 6.995436),
    ("ALDI SÜD", "Heidestraße 163-165", "51147", 50.859209, 7.09993),
    ("ALDI SÜD", "Im Gewerbegebiet Pesch 1", "50767", 51.004253, 6.874129),
    ("ALDI SÜD", "Kaiserstraße 95", "51145", 50.881462, 7.069809),
    ("ALDI SÜD", "Kalker Hauptstraße 145", "51103", 50.937958, 7.002424),
    ("ALDI SÜD", "Kölner Straße 70", "50859", 50.946953, 6.847039),
    ("ALDI SÜD", "Longericher Straße 44-46", "50739", 50.984355, 6.914155),
    ("ALDI SÜD", "Marienstraße 147-159", "50825", 50.957724, 6.907195),
    ("ALDI SÜD", "Mathias-Brüggen-Straße 112", "50829", 50.983138, 6.887633),
    ("ALDI SÜD", "Max-Wallraf-Straße 6", "50933", 50.941139, 6.893101),
    ("ALDI SÜD", "Neue Eiler Straße 41", "51145", 50.895886, 7.072883),
    ("ALDI SÜD", "Neuer Weyerstraßerweg 3", "50969", 50.90676, 6.933615),
    ("ALDI SÜD", "Neusser Landstraße 378", "50769", 51.070737, 6.859377),
    ("ALDI SÜD", "Niehler Kirchweg 67", "50733", 50.972063, 6.953109),
    ("ALDI SÜD", "Olpener Straße 385 - 387", "51109", 50.942636, 7.045547),
    ("ALDI SÜD", "Osterather Straße 26", "50739", 50.960105, 6.937854),
    ("ALDI SÜD", "Otto-Hahn-Straße 19", "50997", 50.85927, 6.970676),
    ("ALDI SÜD", "Poller Kirchweg 76", "51105", 50.917511, 6.983881),
    ("ALDI SÜD", "Radiumstraße 22", "51069", 50.971827, 7.072871),
    ("ALDI SÜD", "Rather Mauspfad 9a", "51107", 50.918722, 7.096973),
    ("ALDI SÜD", "Rhöndorfer Straße 2", "50939", 50.917723, 6.935586),
    ("ALDI SÜD", "Richmodstraße 31", "50667", 50.938372, 6.947594),
    ("ALDI SÜD", "Roggendorfstraße 76", "51061", 51.001463, 6.987567),
    ("ALDI SÜD", "Steyler Straße 15", "51067", 50.966561, 7.03572),
    ("ALDI SÜD", "Stollwerckstraße 6", "51149", 50.903729, 7.02586),
    ("ALDI SÜD", "Toni-Welter-Straße 2", "50765", 51.014589, 6.890908),
    ("ALDI SÜD", "Unter Linden 280", "50859", 50.960048, 6.83185),
    ("ALDI SÜD", "Venloer Straße 181", "50823", 50.945227, 6.926553),
    ("ALDI SÜD", "Venloer Straße 377", "50825", 50.950199, 6.916348),
    ("ALDI SÜD", "Venloer Straße 41", "50672", 50.941792, 6.933701),
    ("ALDI SÜD", "Venloer Straße 760", "50827", 50.963105, 6.89097),
    ("ALDI SÜD", "Wipperfürther Straße 35", "51103", 50.944685, 6.999472),
    ("EDEKA", "Berliner Straße 829", "51069", 50.996392, 7.036211),
    ("EDEKA", "Bitterstraße 4", "50769", 51.063651, 6.860981),
    ("EDEKA", "Bochumer Straße 2", "51103", 50.940427, 7.021264),
    ("EDEKA", "Frohnhofstraße 26", "50765", 51.014721, 6.858785),
    ("EDEKA", "Gilgaustraße 29", "51149", 50.898361, 7.029549),
    ("EDEKA", "Godorfer Hauptstraße 165", "50997", 50.857039, 6.973983),
    ("EDEKA", "Hohenstaufenring 28", "50674", 50.931168, 6.941203),
    ("EDEKA", "Horbeller Straße 2", "50858", 50.919805, 6.857824),
    ("EDEKA", "Jungbluthgasse 9", "50858", 50.930864, 6.852963),
    ("EDEKA", "Longericher Straße 534", "50739", 50.997345, 6.913998),
    ("EDEKA", "Mengenicher Straße 26", "50767", 50.99648, 6.8728),
    ("EDEKA", "Olpener Straße 397-401", "51109", 50.943108, 7.045549),
    ("EDEKA", "Ossendorfer Straße 306", "50827", 50.966606, 6.911945),
    ("EDEKA", "Ostheimer Straße 42", "51103", 50.93324, 7.019886),
    ("EDEKA", "Sankt-Sebastianus-Straße 14", "51147", 50.85639, 7.081254),
    ("EDEKA", "Sinnersdorfer Straße 66", "50769", 51.051003, 6.849633),
    ("EDEKA", "Unter Linden 286", "50859", 50.960848, 6.83066),
    ("Kaufland", "Boltensternstraße 104-112", "50735", 50.972814, 6.977713),
    ("Kaufland", "Frankfurter Straße 87a", "51065", 50.958887, 7.015029),
    ("Kaufland", "Gremberger Straße 200", "51105", 50.925854, 7.006964),
    ("Kaufland", "Kalker Hauptstraße 112", "51103", 50.93761, 7.001507),
    ("Lidl", "Amsterdamer Straße 236b", "50735", 50.97912, 6.969698),
    ("Lidl", "An der Pulvermühle 2", "51105", 50.93483, 6.993656),
    ("Lidl", "Bergisch Gladbacher Straße 190", "51063", 50.964794, 7.023992),
    ("Lidl", "Bonner Straße 243", "50968", 50.909472, 6.963966),
    ("Lidl", "Bonner Wall 114-116", "50677", 50.91832, 6.95251),
    ("Lidl", "Dieselstraße 1-3", "50859", 50.946243, 6.841568),
    ("Lidl", "Düsseldorfer Straße 177", "51063", 50.977852, 7.001227),
    ("Lidl", "Elbeallee 11", "50765", 51.025294, 6.889092),
    ("Lidl", "Emil-Hoffmann-Straße 42", "50996", 50.867921, 6.99037),
    ("Lidl", "Friedrich-Naumann-Straße 1", "51145", 50.899968, 7.075974),
    ("Lidl", "Gremberger Straße 132", "51105", 50.927322, 7.004291),
    ("Lidl", "Habsburgerring 2", "50674", 50.934995, 6.939589),
    ("Lidl", "Heidestraße 38", "51147", 50.857802, 7.091648),
    ("Lidl", "Hornstraße 88", "50823", 50.95717, 6.939723),
    ("Lidl", "Kaiserstraße 99", "51145", 50.880774, 7.069642),
    ("Lidl", "Karlsruher Straße 21", "51065", 50.950617, 7.00054),
    ("Lidl", "Kasernenstraße 2", "51103", 50.940142, 7.013705),
    ("Lidl", "Kölner Straße 8", "51149", 50.893946, 7.04797),
    ("Lidl", "Leyendeckerstraße 2a", "50825", 50.951007, 6.908383),
    ("Lidl", "Longericher Straße 181-183", "50739", 50.978891, 6.923441),
    ("Lidl", "Marienheider Straße 1", "51069", 50.999718, 7.036897),
    ("Lidl", "Neumarkt 8-10", "50667", 50.9369, 6.947991),
    ("Lidl", "Neusser Straße 774", "50737", 50.989606, 6.945028),
    ("Lidl", "Olpener Straße 401", "51109", 50.943329, 7.046697),
    ("Lidl", "Raderberger Straße 211", "50968", 50.904571, 6.956963),
    ("Lidl", "Rhöndorfer Straße 12", "50939", 50.916003, 6.934246),
    ("Lidl", "Ringstraße 48", "50996", 50.886979, 6.99443),
    ("Lidl", "Rochusstraße 235", "50827", 50.96538, 6.904834),
    ("Lidl", "Rösrather Straße 87", "51107", 50.929976, 7.048123),
    ("Lidl", "Sebastianstraße 28", "50735", 50.983372, 6.961941),
    ("Lidl", "Siegburger Straße 120", "50679", 50.922037, 6.981795),
    ("Lidl", "Waffenschmidtstraße 9", "50767", 51.002928, 6.873824),
    ("Lidl", "Wasserwerkstraße 8", "51067", 50.97543, 7.056661),
    ("Lidl", "Weyerstraße 112", "50676", 50.929891, 6.942104),
    ("Lidl", "Wiener Platz 1", "51065", 50.962397, 7.005022),
    ("Netto", "Aachener Straße 64", "50674", 50.936683, 6.933563),
    ("Netto", "Am Haelentor 2", "50858", 50.924268, 6.873933),
    ("Netto", "Breite Straße 80-90", "50667", 50.939087, 6.949172),
    ("Netto", "Brühler Landstraße 438", "50997", 50.860198, 6.925092),
    ("Netto", "Buchforststraße 1", "51103", 50.940872, 7.00814),
    ("Netto", "Dieselstraße 21", "50859", 50.946598, 6.846781),
    ("Netto", "Edelhofstraße 15", "51061", 50.999691, 6.980662),
    ("Netto", "Escher Straße 88", "50739", 50.959202, 6.940402),
    ("Netto", "Geiersbergstraße 78", "50765", 51.036756, 6.883289),
    ("Netto", "Gremberger Straße 16", "51105", 50.930794, 6.994048),
    ("Netto", "Hauptstraße 100", "50859", 50.967437, 6.84015),
    ("Netto", "Höninger Weg 290-294", "50969", 50.906404, 6.941696),
    ("Netto", "Kuseler Straße 3-5", "50739", 50.969722, 6.928995),
    ("Netto", "Mailänder Passage 1", "50765", 51.020691, 6.896621),
    ("Netto", "Markgrafenstraße 81", "51063", 50.969967, 7.010411),
    ("Netto", "Marsiliusstraße 34", "50937", 50.919589, 6.923032),
    ("Netto", "Merheimer Straße 318", "50733", 50.970888, 6.947436),
    ("Netto", "Merheimer Straße 54", "50733", 50.958592, 6.9498),
    ("Netto", "Moses-Heß-Straße 16", "51061", 50.985876, 6.996889),
    ("Netto", "Mühlenstraße 53", "51143", 50.883267, 7.058489),
    ("Netto", "Neusser Straße 614", "50737", 50.982548, 6.948642),
    ("Netto", "Nobelstraße 51", "51107", 50.932737, 7.027572),
    ("Netto", "Olpener Straße 779", "51109", 50.946291, 7.073341),
    ("Netto", "Oskar-Jäger-Straße 54", "50825", 50.9448, 6.909292),
    ("Netto", "Severinstraße 83", "50678", 50.925526, 6.958147),
    ("Netto", "Siegburger Straße 382", "51105", 50.915708, 6.991778),
    ("Netto", "St.-Tönnis-Straße 114", "50769", 51.060615, 6.85961),
    ("Netto", "Theodor-Heuss-Straße 24", "51149", 50.896354, 7.065142),
    ("Netto", "Tiergartenstraße 1-3", "51145", 50.876115, 7.086486),
    ("Netto", "Venloer Straße 474", "50825", 50.954787, 6.909401),
    ("Netto", "Venloer Straße 899", "50829", 50.964066, 6.885146),
    ("Netto", "Weismantelweg 18", "51109", 50.933154, 7.060802),
    ("Netto", "Wesselinger Straße 9", "50999", 50.859535, 7.003953),
    ("Netto", "Westfeldgasse 3", "51143", 50.868994, 7.045825),
    ("Netto", "Wilhelm-Mauser-Straße 19", "50827", 50.956722, 6.896837),
    ("REWE", "Aachener Straße 382", "50933", 50.93746, 6.900402),
    ("REWE", "Am Weidenpesch 16", "50858", 50.932061, 6.856458),
    ("REWE", "Bergisch Gladbacher Straße 1007", "51069", 50.980443, 7.072213),
    ("REWE", "Bergisch Gladbacher Straße 380", "51067", 50.966164, 7.032939),
    ("REWE", "Bergisch Gladbacher Straße 669", "51067", 50.972539, 7.052157),
    ("REWE", "Berliner Straße 281", "51061", 50.982863, 7.024977),
    ("REWE", "Bonner Str. 211", "50968", 50.91163, 6.96318),
    ("REWE", "Bonner Str. 350", "50968", 50.90313, 6.96383),
    ("REWE", "Brüsseler Straße 62", "50674", 50.9379, 6.934805),
    ("REWE", "Buchheimer Straße 53-59", "51063", 50.962625, 7.003478),
    ("REWE", "Dellbrücker Hauptstraße 92-94", "51069", 50.976187, 7.073268),
    ("REWE", "Deutzer Freiheit 84", "50679", 50.936709, 6.974785),
    ("REWE", "Eigelstein 80-88", "50668", 50.948298, 6.957053),
    ("REWE", "Florenzer Straße 24-28", "50765", 51.02239, 6.89674),
    ("REWE", "Frankfurter Str. 63", "51065", 50.95889, 7.00955),
    ("REWE", "Friedrich-Ebert-Platz 4", "51143", 50.884548, 7.056671),
    ("REWE", "Friedrich-Karl-Straße 245", "50735", 50.975364, 6.964587),
    ("REWE", "Goltsteinstraße 91b", "50968", 50.907465, 6.970832),
    ("REWE", "Hatzfeldstraße 14a", "51069", 50.972164, 7.073432),
    ("REWE", "Hauptstraße 128", "50996", 50.891447, 6.996113),
    ("REWE", "Heidestraße 161", "51147", 50.859457, 7.098959),
    ("REWE", "Hermeskeiler Str. 18", "50935", 50.91704, 6.90643),
    ("REWE", "Hohe Straße 30a", "50667", 50.935505, 6.9567),
    ("REWE", "Hohenstaufenring 29", "50674", 50.931553, 6.940175),
    ("REWE", "Hohenzollernring 20", "50672", 50.93768, 6.9396),
    ("REWE", "Hohenzollernring 79-83", "50672", 50.94134, 6.93977),
    ("REWE", "Humboldtstraße 131", "51145", 50.892039, 7.068213),
    ("REWE", "Händelstraße 15", "50674", 50.93423, 6.935876),
    ("REWE", "Höninger Weg 185", "50969", 50.911183, 6.941618),
    ("REWE", "Im Weidenbruch 136", "51061", 50.981462, 7.035847),
    ("REWE", "Kalker Hauptstr. 55", "51103", 50.93776, 6.99803),
    ("REWE", "Kennedystraße 1", "51147", 50.879033, 7.122544),
    ("REWE", "Lenauplatz 3", "50825", 50.957455, 6.918607),
    ("REWE", "Luxemburger Straße 150", "50937", 50.920768, 6.932407),
    ("REWE", "Luxemburger Straße 299", "50939", 50.913362, 6.925365),
    ("REWE", "Merheimer Straße 432", "50739", 50.974968, 6.947292),
    ("REWE", "Neumarkt 35-37", "50667", 50.93556, 6.947002),
    ("REWE", "Neusser Straße 100", "50670", 50.955695, 6.956779),
    ("REWE", "Neusser Straße 206-208", "50733", 50.961284, 6.954641),
    ("REWE", "Neusser Straße 254", "50733", 50.963758, 6.954082),
    ("REWE", "Neusser Straße 292-294", "50733", 50.965414, 6.953752),
    ("REWE", "Neusser Straße 5-7", "50670", 50.951379, 6.956846),
    ("REWE", "Nohlstraße 24-26", "50733", 50.95913, 6.946499),
    ("REWE", "Olpener Straße 908-910", "51109", 50.945028, 7.077151),
    ("REWE", "Rambouxstraße 327", "50737", 50.994527, 6.925915),
    ("REWE", "Reiherstraße 31", "50997", 50.874445, 6.958669),
    ("REWE", "Rhöndorfer Straße 19", "50939", 50.914109, 6.934045),
    ("REWE", "Rudolfplatz 9", "50674", 50.936136, 6.939516),
    ("REWE", "Rösrather Str. 467", "51107", 50.92469, 7.07551),
    ("REWE", "Salierring 47-53", "50677", 50.927925, 6.942961),
    ("REWE", "Sandweg 120-122", "50827", 50.966743, 6.897684),
    ("REWE", "Schwertnergasse 1", "50667", 50.93876, 6.95226),
    ("REWE", "Severinstraße 93-95", "50678", 50.925977, 6.958045),
    ("REWE", "Siegburger Straße 369", "51105", 50.916321, 6.991452),
    ("REWE", "Stammheimer Ring 86", "51061", 50.98798, 6.992524),
    ("REWE", "Stammheimer Straße 103-105", "50735", 50.96471, 6.976041),
    ("REWE", "Stolberger Straße 345", "50933", 50.94174, 6.888354),
    ("REWE", "Subbelrather Str. 273-275", "50825", 50.95484, 6.91694),
    ("REWE", "Subbelrather Straße 168", "50823", 50.952153, 6.925777),
    ("REWE", "Sülzburgstraße 33-35", "50937", 50.917511, 6.925105),
    ("REWE", "Sülzgürtel 47", "50937", 50.915649, 6.918291),
    ("REWE", "Venloer Straße 23", "50672", 50.941621, 6.936404),
    ("REWE", "Venloer Straße 287", "50823", 50.947983, 6.92069),
    ("REWE", "Venloer Straße 310-312", "50823", 50.949156, 6.918804),
    ("REWE", "Venloer Straße 41", "50672", 50.942095, 6.93412),
    ("REWE", "Venloer Straße 601-603", "50827", 50.957266, 6.899141),
    ("REWE", "Vogelsanger Straße 16", "50823", 50.944422, 6.925517),
    ("REWE", "Waidmarkt 1-3", "50676", 50.93139, 6.956112),
    ("REWE", "Waldecker Straße 19", "51065", 50.948355, 7.005843),
    ("REWE", "Weißdornweg 2", "50997", 50.880277, 6.963952),
    ("REWE", "Weißer Straße 124", "50999", 50.882053, 7.011548),
    ("REWE", "Widdersdorfer Straße 219", "50825", 50.945184, 6.899499),
    ("REWE", "Wilhelm-Ruppert-Straße 27-29", "51147", 50.857694, 7.089943),
    ("REWE", "Zehnthofstraße 2", "51107", 50.931022, 7.040463),
]

START = "Neumarkt, 50667 Köln"
CENTER = (50.93585, 6.94826)
CHAINS = ["REWE", "ALDI SÜD", "Lidl", "Netto", "EDEKA", "Kaufland", "Penny"]
DEPTS = [
    "Obst & Gemüse",
    "Molkerei, Käse & Eier",
    "Fleisch, Wurst & Fisch",
    "Backwaren & Aufstriche",
    "Grundnahrungsmittel & Vorrat",
    "Tiefkühlkost",
    "Getränke",
    "Süßwaren & Snacks",
]


def norm(s):
    return " ".join(re.findall(r"\w+", s.casefold().replace("_", " ")))


def has(text, term):
    return bool(term and re.search(r"\b" + re.escape(term) + r"\b", text))


def store(x):
    t = x["tags"]
    name = norm(" ".join(t.get(k, "") for k in ("brand", "name", "operator")))
    chain = next((c for c in CHAINS if has(name, norm(c).split()[0])), None)
    if not chain or "getränke" in name or "rewe to go" in name or "aldi nord" in name:
        return
    point = x.get("center", x)
    street = t.get("addr:street", "")
    number = t.get("addr:housenumber", "")
    city = t.get("addr:city", "")
    address = (
        f"{street} {number}, {t.get('addr:postcode', '')} {city}".strip(" ,")
        if street and number
        else ""
    )
    return chain, address, round(float(point["lat"]), 6), round(float(point["lon"]), 6)


# © OpenStreetMap contributors, ODbL 1.0, BBBike Koeln 2026-12-12
PLACES = {
    "50667": (50.938418, 6.953729),
    "50668": (50.948811, 6.95918),
    "50670": (50.949159, 6.951214),
    "50672": (50.940722, 6.938884),
    "50674": (50.932365, 6.936568),
    "50676": (50.93172, 6.950343),
    "50677": (50.921691, 6.952194),
    "50678": (50.923483, 6.960819),
    "50679": (50.934958, 6.976837),
    "50733": (50.963816, 6.952851),
    "50735": (50.978172, 6.964883),
    "50737": (50.990285, 6.932516),
    "50739": (50.978298, 6.927584),
    "50765": (51.019998, 6.872804),
    "50767": (51.003583, 6.88649),
    "50769": (51.04497, 6.887399),
    "50823": (50.949797, 6.923498),
    "50825": (50.956685, 6.914036),
    "50827": (50.965443, 6.900378),
    "50829": (50.968226, 6.875589),
    "50858": (50.933611, 6.853296),
    "50859": (50.954429, 6.831113),
    "50931": (50.930646, 6.916229),
    "50933": (50.94156, 6.881621),
    "50935": (50.921339, 6.905378),
    "50937": (50.917652, 6.922245),
    "50939": (50.911357, 6.92758),
    "50968": (50.903915, 6.963772),
    "50969": (50.907779, 6.941126),
    "50996": (50.885321, 6.99256),
    "50997": (50.865937, 6.952058),
    "50999": (50.871544, 7.014589),
    "51061": (50.988198, 7.01515),
    "51063": (50.968333, 7.005585),
    "51065": (50.955931, 7.010785),
    "51067": (50.96773, 7.042909),
    "51069": (50.983005, 7.063424),
    "51103": (50.940711, 7.012852),
    "51105": (50.921345, 6.995358),
    "51107": (50.924911, 7.063775),
    "51109": (50.942947, 7.063971),
    "51143": (50.865539, 7.0394),
    "51145": (50.885509, 7.078029),
    "51147": (50.86023, 7.09657),
    "51149": (50.8999, 7.041248),
    "bayenthal": (50.911058, 6.969238),
    "bickendorf": (50.959889, 6.901151),
    "bilderstöckchen": (50.966501, 6.932668),
    "blumenberg": (51.036924, 6.886195),
    "bocklemünd": (50.973636, 6.865748),
    "braunsfeld": (50.936511, 6.899183),
    "brück": (50.945627, 7.079518),
    "buchforst": (50.950562, 7.005472),
    "buchheim": (50.961487, 7.024001),
    "chorweiler": (51.022062, 6.898633),
    "dellbrück": (50.975921, 7.074106),
    "deutz": (50.936759, 6.973046),
    "dünnwald": (51.0, 7.038611),
    "ehrenfeld": (50.948864, 6.919893),
    "eil": (50.895408, 7.078521),
    "elsdorf": (50.87246, 7.082084),
    "ensen": (50.897202, 7.031151),
    "esch": (51.013668, 6.857118),
    "finkenberg": (50.896079, 7.0646),
    "flittard": (51.002049, 6.977086),
    "fühlingen": (51.03744, 6.904519),
    "godorf": (50.849154, 6.97535),
    "gremberghoven": (50.904738, 7.054786),
    "grengel": (50.87989, 7.101859),
    "hahnwald": (50.873819, 6.978927),
    "heimersdorf": (51.008597, 6.901903),
    "heumar": (50.917223, 7.080591),
    "holweide": (50.969303, 7.049574),
    "höhenberg": (50.941003, 7.026215),
    "höhenhaus": (50.985651, 7.03482),
    "innenstadt": (50.93585, 6.94826),
    "junkersdorf": (50.931753, 6.855169),
    "kalk": (50.939102, 7.00327),
    "klettenberg": (50.90981, 6.924653),
    "köln": (50.93585, 6.94826),
    "langel": (50.849068, 7.011603),
    "lind": (50.84899, 7.102453),
    "lindenthal": (50.929897, 6.9144),
    "longerich": (50.997324, 6.913713),
    "lövenich": (50.946106, 6.829121),
    "mauenheim": (50.973039, 6.946731),
    "mengenich": (50.980729, 6.860134),
    "merheim": (50.950419, 7.048598),
    "meschenich": (50.860585, 6.927259),
    "mülheim": (50.965903, 7.0078),
    "müngersdorf": (50.940496, 6.879382),
    "neubrück": (50.935389, 7.058893),
    "neuehrenfeld": (50.958512, 6.924394),
    "neumarkt": (50.93585, 6.94826),
    "niehl": (50.989829, 6.962707),
    "nippes": (50.964094, 6.953936),
    "ossendorf": (50.966872, 6.905747),
    "ostheim": (50.931393, 7.045736),
    "pesch": (50.998412, 6.876805),
    "poll": (50.912101, 6.988889),
    "porz": (50.885586, 7.057892),
    "raderberg": (50.907988, 6.961169),
    "rath": (50.922667, 7.088613),
    "riehl": (50.963913, 6.976871),
    "rodenkirchen": (50.892851, 6.994497),
    "rondorf": (50.873124, 6.954874),
    "seeberg": (51.015972, 6.915926),
    "stammheim": (50.986393, 6.989327),
    "südstadt": (50.921, 6.96),
    "sülz": (50.918928, 6.924093),
    "sürth": (50.862273, 7.006773),
    "urbach": (50.880978, 7.081889),
    "vingst": (50.932954, 7.021241),
    "vogelsang": (50.956117, 6.880102),
    "volkhoven": (51.017891, 6.888591),
    "wahn": (50.858854, 7.085497),
    "wahnheide": (50.859911, 7.103522),
    "weiden": (50.938184, 6.830792),
    "weidenpesch": (50.983, 6.946341),
    "weiler": (51.023671, 6.882457),
    "weiss": (50.872782, 7.028846),
    "westhoven": (50.898321, 7.022011),
    "widdersdorf": (50.964996, 6.830825),
    "zollstock": (50.909869, 6.941747),
    "zündorf": (50.865926, 7.042982),
}
FALLBACK = [
    ("ALDI SÜD", "Ackerstraße 92-94, 51065 Köln", 50.959567, 7.017193),
    ("ALDI SÜD", "Am Feldrain 38, 50999 Köln", 50.871691, 7.013397),
    ("ALDI SÜD", "Bergisch Gladbacher Straße 634, 51067 Köln", 50.971058, 7.050428),
    ("ALDI SÜD", "Berrischstraße 85, 50769 Köln", 51.049711, 6.852549),
    ("ALDI SÜD", "Boltensternstraße 337, 50735 Köln", 50.978048, 6.97058),
    ("ALDI SÜD", "Brühler Landstraße 401, 50997 Köln", 50.862259, 6.928168),
    ("ALDI SÜD", "Clevischer Ring 94, 51063 Köln", 50.967707, 7.007284),
    ("ALDI SÜD", "Dürener Straße 56-60, 50931 Köln", 50.932777, 6.9236),
    ("ALDI SÜD", "Düsseldorfer Straße 336, 51061 Köln", 50.988732, 7.001664),
    ("ALDI SÜD", "Emmy-Noether-Straße 10, 50858 Köln", 50.918111, 6.850048),
    ("ALDI SÜD", "Frankfurter Straße 19, 51065 Köln", 50.960954, 7.006561),
    ("ALDI SÜD", "Gremberger Straße 151, 51105 Köln", 50.927904, 7.006064),
    ("ALDI SÜD", "Grüner Weg 2, 50825 Köln", 50.948614, 6.911809),
    ("ALDI SÜD", "Hauptstraße 106, 50996 Köln", 50.892562, 6.995436),
    ("ALDI SÜD", "Heidestraße 163-165, 51147 Köln", 50.859221, 7.09992),
    ("ALDI SÜD", "Im Gewerbegebiet Pesch 1, 50767 Köln", 51.004254, 6.874107),
    ("ALDI SÜD", "Kaiserstraße 95, 51145 Köln", 50.88147, 7.069778),
    ("ALDI SÜD", "Kalker Hauptstraße 145, 51103 Köln", 50.937958, 7.002424),
    ("ALDI SÜD", "Kölner Straße 70, 50859 Köln", 50.94696, 6.847004),
    ("ALDI SÜD", "Longericher Straße 44-46, 50739 Köln", 50.984342, 6.914129),
    ("ALDI SÜD", "Marienstraße 147-159, 50825", 50.957735, 6.907177),
    ("ALDI SÜD", "Mathias-Brüggen-Straße 112, 50829 Köln", 50.983124, 6.887585),
    ("ALDI SÜD", "Max-Wallraf-Straße 6, 50933 Köln", 50.941151, 6.893061),
    ("ALDI SÜD", "Neue Eiler Straße 41, 51145 Köln", 50.895886, 7.072835),
    ("ALDI SÜD", "Neuer Weyerstraßerweg 3, 50969 Köln", 50.90679, 6.933584),
    ("ALDI SÜD", "Neusser Landstraße 378, 50769 Köln", 51.070741, 6.859361),
    ("ALDI SÜD", "Niehler Kirchweg 67, 50733 Köln", 50.972065, 6.95308),
    ("ALDI SÜD", "Olpener Straße 385 - 387, 51109 Köln", 50.942636, 7.045518),
    ("ALDI SÜD", "Osterather Straße 26, 50739 Köln", 50.960098, 6.937807),
    ("ALDI SÜD", "Otto-Hahn-Straße 19, 50997 Köln", 50.85927, 6.970676),
    ("ALDI SÜD", "Poller Kirchweg 76, 51105 Köln", 50.917526, 6.983894),
    ("ALDI SÜD", "Radiumstraße 22, 51069 Köln", 50.971827, 7.072871),
    ("ALDI SÜD", "Rather Mauspfad 9a, 51107 Köln", 50.918724, 7.09698),
    ("ALDI SÜD", "Rhöndorfer Straße 2, 50939 Köln", 50.917726, 6.93556),
    ("ALDI SÜD", "Richmodstraße 31, 50667 Köln", 50.938372, 6.947594),
    ("ALDI SÜD", "Roggendorfstraße 76, 51061 Köln", 51.001469, 6.987557),
    ("ALDI SÜD", "Steyler Straße 15, 51067 Köln", 50.966565, 7.035697),
    ("ALDI SÜD", "Stollwerckstraße 6, 51149 Köln", 50.903734, 7.025859),
    ("ALDI SÜD", "Sülzburgstraße 44-46, 50937 Köln", 50.916221, 6.926412),
    ("ALDI SÜD", "Toni-Welter-Straße 2, 50765 Köln", 51.014595, 6.890888),
    ("ALDI SÜD", "Unter Linden 280, 50859 Köln", 50.960082, 6.831863),
    ("ALDI SÜD", "Venloer Straße 181, 50823 Köln", 50.945212, 6.926526),
    ("ALDI SÜD", "Venloer Straße 377, 50825 Köln", 50.950199, 6.916348),
    ("ALDI SÜD", "Venloer Straße 41, 50672 Köln", 50.941825, 6.933699),
    ("ALDI SÜD", "Venloer Straße 760, 50827 Köln", 50.963074, 6.890978),
    ("ALDI SÜD", "Wipperfürther Straße 35, 51103 Köln", 50.944682, 6.999424),
    ("EDEKA", "Berliner Straße 829, 51069 Köln", 50.996386, 7.036228),
    ("EDEKA", "Berrenrather Straße 339, 50937 Köln", 50.916788, 6.923692),
    ("EDEKA", "Bitterstraße 4, 50769 Köln", 51.063653, 6.860979),
    ("EDEKA", "Bochumer Straße 2, 51103", 50.940427, 7.021264),
    ("EDEKA", "Dürener Straße 199-203, 50931 Köln", 50.929999, 6.913973),
    ("EDEKA", "Frohnhofstraße 26, 50765 Köln", 51.014728, 6.858777),
    ("EDEKA", "Gilgaustraße 29, 51149 Köln", 50.898361, 7.029549),
    ("EDEKA", "Godorfer Hauptstraße 165, 50997 Köln", 50.857039, 6.973983),
    ("EDEKA", "Hohenstaufenring 28, 50674 Köln", 50.931168, 6.941203),
    ("EDEKA", "Jungbluthgasse 9, 50858 Köln", 50.930864, 6.852963),
    ("EDEKA", "Longericher Straße 534, 50739 Köln", 50.997371, 6.914015),
    ("EDEKA", "Mengenicher Straße 26, 50767 Köln", 50.996481, 6.872787),
    ("EDEKA", "Ossendorfer Straße 306, 50827 Köln", 50.966635, 6.911937),
    ("EDEKA", "Sankt-Sebastianus-Straße 14, 51147 Köln", 50.856407, 7.081272),
    ("EDEKA", "Sinnersdorfer Straße 66, 50769 Köln", 51.051003, 6.849633),
    ("EDEKA", "Unter Linden 286, 50859 Köln", 50.960832, 6.830697),
    ("Kaufland", "Boltensternstraße 104-112, 50735 Köln", 50.972834, 6.977703),
    ("Kaufland", "Frankfurter Straße 87a, 51065 Köln", 50.958844, 7.014969),
    ("Kaufland", "Gremberger Straße 200, 51105 Köln", 50.92579, 7.006835),
    ("Kaufland", "Kalker Hauptstraße 112, 51103 Köln", 50.93761, 7.001507),
    ("Kaufland", "Thebäerstraße 9, 50823 Köln", 50.946354, 6.921855),
    ("Lidl", "Amsterdamer Straße 236b, 50735 Köln", 50.979104, 6.969671),
    ("Lidl", "An der Pulvermühle 2, 51105 Köln", 50.934866, 6.993635),
    ("Lidl", "Bergisch Gladbacher Straße 190, 51063 Köln", 50.964777, 7.02397),
    ("Lidl", "Bonner Straße 243, 50968 Köln", 50.909482, 6.963953),
    ("Lidl", "Bonner Wall 114-116, 50677 Köln", 50.918324, 6.952489),
    ("Lidl", "Dieselstraße 1-3, 50859 Köln", 50.946282, 6.841534),
    ("Lidl", "Düsseldorfer Straße 177, 51063 Köln", 50.977895, 7.001198),
    ("Lidl", "Elbeallee 11, 50765 Köln", 51.025312, 6.889057),
    ("Lidl", "Emil-Hoffmann-Straße 42, 50996 Köln", 50.867907, 6.990353),
    ("Lidl", "Friedrich-Naumann-Straße 1, 51145 Köln", 50.89999, 7.075958),
    ("Lidl", "Gremberger Straße 132, 51105 Köln", 50.927339, 7.004277),
    ("Lidl", "Habsburgerring 2, 50674", 50.934995, 6.939589),
    ("Lidl", "Heidestraße 38, 51147 Köln", 50.857807, 7.091584),
    ("Lidl", "Hornstraße 88, 50823 Köln", 50.957165, 6.939689),
    ("Lidl", "Kaiserstraße 99, 51145 Köln", 50.880761, 7.069582),
    ("Lidl", "Karlsruher Straße 21, 51065 Köln", 50.950628, 7.00058),
    ("Lidl", "Kasernenstraße 2, 51103 Köln", 50.940185, 7.013669),
    ("Lidl", "Kölner Straße 8, 51149 Köln", 50.893969, 7.047974),
    ("Lidl", "Leyendeckerstraße 2a, 50825 Köln", 50.951004, 6.908376),
    ("Lidl", "Longericher Straße 181-183, 50739 Köln", 50.978884, 6.923411),
    ("Lidl", "Marienheider Straße 1, 51069 Köln", 50.999745, 7.036874),
    ("Lidl", "Neumarkt 8-10, 50667 Köln", 50.9369, 6.947991),
    ("Lidl", "Neusser Straße 774, 50737 Köln", 50.98963, 6.945037),
    ("Lidl", "Olpener Straße 401, 51109 Köln", 50.943335, 7.046684),
    ("Lidl", "Raderberger Straße 211, 50968 Köln", 50.904576, 6.956926),
    ("Lidl", "Rhöndorfer Straße 12, 50939 Köln", 50.916013, 6.934241),
    ("Lidl", "Ringstraße 48, 50996 Köln", 50.886982, 6.99444),
    ("Lidl", "Rochusstraße 235, 50827 Köln", 50.965374, 6.904837),
    ("Lidl", "Rösrather Straße 87, 51107 Köln", 50.929977, 7.048123),
    ("Lidl", "Sebastianstraße 28, 50735 Köln", 50.983389, 6.961928),
    ("Lidl", "Siegburger Straße 120, 50679 Köln", 50.922019, 6.981774),
    ("Lidl", "Waffenschmidtstraße 9, 50767 Köln", 51.002931, 6.873819),
    ("Lidl", "Wasserwerkstraße 8, 51067 Köln", 50.975421, 7.056656),
    ("Lidl", "Weyerstraße 112, 50676 Köln", 50.929891, 6.942104),
    ("Lidl", "Wiener Platz 1, 51065 Köln", 50.962397, 7.005022),
    ("Lidl", "Zülpicher Straße 297, 50937 Köln", 50.922027, 6.921363),
    ("Netto", "Aachener Straße 64, 50674 Köln", 50.936683, 6.933563),
    ("Netto", "Am Haelentor 2, 50858 Köln", 50.924268, 6.873933),
    ("Netto", "Breite Straße 80-90, 50667 Köln", 50.939087, 6.949172),
    ("Netto", "Brühler Landstraße 438, 50997 Köln", 50.860187, 6.92507),
    ("Netto", "Buchforststraße 1, 51103 Köln", 50.940872, 7.00814),
    ("Netto", "Dieselstraße 21, 50859 Köln", 50.946607, 6.846762),
    ("Netto", "Edelhofstraße 15, 51061 Köln", 50.999737, 6.980646),
    ("Netto", "Escher Straße 88, 50739 Köln", 50.959202, 6.940402),
    ("Netto", "Geiersbergstraße 78, 50765 Köln", 51.036756, 6.883289),
    ("Netto", "Hauptstraße 100, 50859 Köln", 50.967431, 6.840098),
    ("Netto", "Höninger Weg 290-294, 50969 Köln", 50.906404, 6.941696),
    ("Netto", "Kuseler Straße 3-5, 50739 Köln", 50.969727, 6.928957),
    ("Netto", "Lindenthalgürtel 69, 50935 Köln", 50.925206, 6.910813),
    ("Netto", "Mailänder Passage 1, 50765 Köln", 51.020691, 6.896621),
    ("Netto", "Markgrafenstraße 81, 51063 Köln", 50.969967, 7.010411),
    ("Netto", "Marsiliusstraße 34, 50937 Köln", 50.919589, 6.923032),
    ("Netto", "Merheimer Straße 318, 50733 Köln", 50.970855, 6.947408),
    ("Netto", "Merheimer Straße 54, 50733", 50.958592, 6.9498),
    ("Netto", "Moses-Heß-Straße 16, 51061", 50.985887, 6.996892),
    ("Netto", "Mühlenstraße 53, 51143 Köln", 50.883267, 7.058489),
    ("Netto", "Neusser Straße 614, 50737 Köln", 50.982531, 6.948651),
    ("Netto", "Nobelstraße 51, 51107 Köln", 50.932754, 7.027539),
    ("Netto", "Olpener Straße 779, 51109 Köln", 50.946291, 7.073341),
    ("Netto", "Oskar-Jäger-Straße 54, 50825 Köln", 50.944826, 6.909256),
    ("Netto", "Severinstraße 83, 50678 Köln", 50.925526, 6.958147),
    ("Netto", "Siegburger Straße 382, 51105 Köln", 50.915708, 6.991778),
    ("Netto", "St.-Tönnis-Straße 114, 50769 Köln", 51.060604, 6.859546),
    ("Netto", "Theodor-Heuss-Straße 24, 51149 Köln", 50.896362, 7.065129),
    ("Netto", "Tiergartenstraße 1-3, 51145 Köln", 50.876115, 7.086486),
    ("Netto", "Venloer Straße 474, 50825 Köln", 50.954787, 6.909401),
    ("Netto", "Venloer Straße 899, 50829 Köln", 50.96409, 6.885132),
    ("Netto", "Weismantelweg 18, 51109 Köln", 50.933166, 7.060801),
    ("Netto", "Wesselinger Straße 9, 50999 Köln", 50.859553, 7.003954),
    ("Netto", "Westfeldgasse 3, 51143 Köln", 50.868984, 7.045829),
    ("Netto", "Wilhelm-Mauser-Straße 19, 50827 Köln", 50.956735, 6.896849),
    ("Penny", "Aachener Straße 1155-1161, 50858 Köln", 50.937894, 6.843352),
    ("Penny", "Am Weidenbach 26-30, 50676 Köln", 50.927534, 6.94533),
    ("Penny", "Dasselstraße 1-3, 50674 Köln", 50.929084, 6.935365),
    ("Penny", "Deutzer Freiheit 96, 50679 Köln", 50.936762, 6.975653),
    ("Penny", "Ehrenfeldgürtel 95, 50823 Köln", 50.951058, 6.916565),
    ("Penny", "Eigelstein 51, 50668 Köln", 50.946852, 6.956413),
    ("Penny", "Goltsteinstraße 91, 50968 Köln", 50.908171, 6.971228),
    ("Penny", "Hansaring 69-73, 50670 Köln", 50.947926, 6.948754),
    ("Penny", "Hardtgenbuscher Kirchweg 111, 51107 Köln", 50.929029, 7.045803),
    ("Penny", "Im Weidenbruch 151, 51061 Köln", 50.98223, 7.034703),
    ("Penny", "Kaiserstraße 6-8, 51145 Köln", 50.881655, 7.081671),
    ("Penny", "Longericher Straße 150, 50739 Köln", 50.97394, 6.932795),
    ("Penny", "Merowingerstraße 33A, 50677 Köln", 50.920511, 6.957204),
    ("Penny", "Neusser Landstraße 364, 50769 Köln", 51.070489, 6.860151),
    ("Penny", "Olpener Straße 45, 51103 Köln", 50.940652, 7.020625),
    ("Penny", "Subbelrather Straße 387-407, 50825 Köln", 50.957088, 6.910513),
    ("Penny", "Sürther Hauptstraße 161, 50999 Köln", 50.866475, 7.014521),
    ("REWE", "Aachener Straße 203-209, 50931 Köln", 50.936405, 6.922286),
    ("REWE", "Aachener Straße 382, 50933 Köln", 50.93746, 6.900402),
    ("REWE", "Am Weidenpesch 16, 50858 Köln", 50.932061, 6.856458),
    ("REWE", "Bergisch Gladbacher Straße 1007, 51069 Köln", 50.980451, 7.072165),
    ("REWE", "Bergisch Gladbacher Straße 380, 51067 Köln", 50.966181, 7.032912),
    ("REWE", "Bergisch Gladbacher Straße 669, 51067 Köln", 50.972545, 7.05214),
    ("REWE", "Berliner Straße 281, 51061 Köln", 50.982877, 7.024962),
    ("REWE", "Boltensternstraße 350, 50735 Köln", 50.980499, 6.969943),
    ("REWE", "Brüsseler Straße 62, 50674 Köln", 50.9379, 6.934805),
    ("REWE", "Buchheimer Straße 53-59, 51063 Köln", 50.962625, 7.003478),
    ("REWE", "Dellbrücker Hauptstraße 92-94, 51069 Köln", 50.976187, 7.073268),
    ("REWE", "Deutzer Freiheit 84, 50679 Köln", 50.936709, 6.974785),
    ("REWE", "Dürener Straße 246-248, 50931 Köln", 50.927479, 6.909444),
    ("REWE", "Eigelstein 80-88, 50668 Köln", 50.948298, 6.957053),
    ("REWE", "Escher Straße 273, 50739 Köln", 50.969258, 6.927004),
    ("REWE", "Frankfurter Straße 390, 51103 Köln", 50.942561, 7.027188),
    ("REWE", "Friedrich-Ebert-Platz 4, 51143 Köln", 50.884548, 7.056671),
    ("REWE", "Friedrich-Karl-Straße 245, 50735 Köln", 50.975367, 6.964558),
    ("REWE", "Goltsteinstraße 91b, 50968 Köln", 50.907465, 6.970817),
    ("REWE", "Hatzfeldstraße 14a, 51069 Köln", 50.972178, 7.073396),
    ("REWE", "Hauptstraße 128, 50996 Köln", 50.891447, 6.996113),
    ("REWE", "Heidestraße 161, 51147 Köln", 50.859441, 7.098931),
    ("REWE", "Hohe Straße 30a, 50667 Köln", 50.935505, 6.9567),
    ("REWE", "Hohenstaufenring 29, 50674 Köln", 50.931553, 6.940175),
    ("REWE", "Humboldtstraße 131, 51145 Köln", 50.892052, 7.068185),
    ("REWE", "Händelstraße 15, 50674 Köln", 50.93423, 6.935876),
    ("REWE", "Höninger Weg 185, 50969", 50.911183, 6.941618),
    ("REWE", "Im Weidenbruch 136, 51061 Köln", 50.981463, 7.035844),
    ("REWE", "Kennedystraße 1, 51147 Köln", 50.879033, 7.122544),
    ("REWE", "Lenauplatz 3, 50825 Köln", 50.957469, 6.91859),
    ("REWE", "Luxemburger Straße 150, 50937", 50.920768, 6.932407),
    ("REWE", "Luxemburger Straße 299, 50939", 50.913362, 6.925365),
    ("REWE", "Merheimer Straße 432, 50739 Köln", 50.974984, 6.947285),
    ("REWE", "Mülheimer Zubringer 140, 51063 Köln", 50.976968, 7.007468),
    ("REWE", "Neumarkt 35-37, 50667 Köln", 50.93556, 6.947002),
    ("REWE", "Neusser Straße 100, 50670 Köln", 50.955695, 6.956779),
    ("REWE", "Neusser Straße 206-208, 50733 Köln", 50.961284, 6.954641),
    ("REWE", "Neusser Straße 254, 50733 Köln", 50.963758, 6.954082),
    ("REWE", "Neusser Straße 292-294, 50733 Köln", 50.965414, 6.953752),
    ("REWE", "Neusser Straße 5-7, 50670 Köln", 50.951379, 6.956846),
    ("REWE", "Nohlstraße 24-26, 50733 Köln", 50.959137, 6.946473),
    ("REWE", "Rambouxstraße 327, 50737 Köln", 50.994527, 6.925915),
    ("REWE", "Reiherstraße 31, 50997 Köln", 50.874445, 6.958669),
    ("REWE", "Rhöndorfer Straße 19, 50939 Köln", 50.914112, 6.934069),
    ("REWE", "Riehler Straße 12-14, 50668 Köln", 50.952493, 6.961843),
    ("REWE", "Rolshover Straße 183, 51105 Köln", 50.927403, 7.000366),
    ("REWE", "Rudolfplatz 9, 50674 Köln", 50.936136, 6.939516),
    ("REWE", "Salierring 47-53, 50677 Köln", 50.927925, 6.942961),
    ("REWE", "Sandweg 120-122, 50827 Köln", 50.966743, 6.897684),
    ("REWE", "Severinstraße 93-95, 50678 Köln", 50.925977, 6.958045),
    ("REWE", "Siegburger Straße 369, 51105 Köln", 50.916321, 6.991452),
    ("REWE", "Stammheimer Straße 103-105, 50735 Köln", 50.964704, 6.976054),
    ("REWE", "Stolberger Straße 345, 50933 Köln", 50.94174, 6.888354),
    ("REWE", "Subbelrather Straße 168, 50823 Köln", 50.952159, 6.925763),
    ("REWE", "Sülzburgstraße 33-35, 50937 Köln", 50.917511, 6.925105),
    ("REWE", "Trankgasse 11, 50667 Köln", 50.943031, 6.959063),
    ("REWE", "Venloer Straße 23, 50672 Köln", 50.941621, 6.936404),
    ("REWE", "Venloer Straße 287, 50823 Köln", 50.947983, 6.92069),
    ("REWE", "Venloer Straße 310-312, 50823 Köln", 50.949156, 6.918804),
    ("REWE", "Venloer Straße 41, 50672 Köln", 50.94208, 6.934139),
    ("REWE", "Venloer Straße 601-603, 50827 Köln", 50.957266, 6.899128),
    ("REWE", "Vogelsanger Straße 16, 50823 Köln", 50.944438, 6.925508),
    ("REWE", "Waidmarkt 1-3, 50676 Köln", 50.93139, 6.956112),
    ("REWE", "Waldecker Straße 19, 51065 Köln", 50.948355, 7.005843),
    ("REWE", "Weißdornweg 2, 50997 Köln", 50.880277, 6.963952),
    ("REWE", "Weißer Straße 124, 50999 Köln", 50.882082, 7.011545),
    ("REWE", "Widdersdorfer Straße 219, 50825 Köln", 50.945184, 6.899499),
    ("REWE", "Widdersdorfer Straße 427, 50933 Köln", 50.94705, 6.88056),
    ("REWE", "Wilhelm-Ruppert-Straße 27-29, 51147 Köln", 50.857709, 7.089968),
]

# Abteilung | Bezeichnung und Suchvarianten | Einheit | Kettenindex:Grundpreis
CATALOG = """1|Mandarinen Mandarine|kg|0:2.49 1:2.29
1|Kopfsalat|Stück|1:1.19
3|Schweinebraten|kg|0:7.99
4|Christstollen Stollen|kg|0:5.99
5|Rotkohl|kg|0:1.75
5|Klöße Knödel|kg|0:2.98
8|Lebkuchen|kg|0:7.63
1|Bananen Banane|kg|0:1.19 1:1.19 2:1.29 3:1.29 4:1.29 5:1.19 6:1.19
1|Äpfel Apfel|kg|0:1.99 1:1.89
1|Birnen Birne|kg|2:2.49
1|Zitronen Zitrone|kg|0:2.99
1|Orangen Orange|kg|1:1.99
1|Erdbeeren|kg|4:5.98
1|Trauben Weintrauben|kg|2:3.98
1|Kartoffeln Kartoffel|kg|1:1.19 0:1.29
1|Tomaten Tomate|kg|0:2.49 2:2.29
1|Gurke Gurken Salatgurke|Stück|1:0.89
1|Zwiebeln Zwiebel|kg|6:1.49
1|Möhren Karotten Möhre Karotte|kg|3:1.29
1|Paprika|kg|0:3.98
1|Brokkoli|kg|2:2.98
1|Eisbergsalat Salat|Stück|4:1.29
2|Milch Vollmilch H-Milch Frischmilch|l|0:1.05 1:0.99 2:0.99 3:1.05 4:1.05 5:0.99 6:0.99
2|Joghurt Naturjoghurt Jogurt|kg|2:1.78 1:1.78 0:1.98
2|Quark Magerquark Speisequark|kg|1:2.78 0:2.98
2|Käse Gouda Schnittkäse|kg|4:7.96 2:7.96 0:8.36
2|Mozzarella|kg|0:7.12
2|Frischkäse|kg|2:4.95
2|Butter Markenbutter Süßrahmbutter|kg|0:7.96 1:7.96 2:7.96 3:8.36 4:8.36 5:7.96 6:7.96
2|Sahne Schlagsahne|kg|1:4.95
2|Eier Ei Freilandeier Hühnereier|Stück|0:0.29 2:0.27 4:0.29
3|Hähnchen Huhn Hähnchenbrust Hähnchenbrustfilet|kg|1:9.99 0:10.99
3|Pute Putenbrust Putenschnitzel|kg|2:10.99
3|Ente Enten|kg|5:7.99
3|Gans Gänse Weihnachtsgans Gänsebraten Gänsekeule|kg|5:10.99
3|Rinderfilet|kg|5:39.99
3|Hackfleisch Hack|kg|0:8.98 1:8.98
3|Schweineschnitzel Schnitzel|kg|2:8.99
3|Salami|kg|0:12.90
3|Schinken Kochschinken|kg|4:11.45
3|Bratwurst Bratwürste|kg|6:7.98
3|Lachs Lachsfilet|kg|1:21.96
3|Forelle|kg|5:12.99
4|Brot Mischbrot Vollkornbrot|kg|0:2.58 2:2.38
4|Brötchen Weizenbrötchen|Stück|1:0.19
4|Toast Toastbrot Buttertoast|kg|4:2.38
4|Marmelade Konfitüre|kg|0:3.98
4|Honig|kg|2:5.98
4|Nusscreme Nutella Nuss-Nougat-Creme|kg|1:4.98
4|Margarine|kg|6:2.98
5|Nudeln Nudel Pasta Spaghetti Penne Fusilli Makkaroni|kg|0:1.58 1:1.58 2:1.58 3:1.78 4:1.58 5:1.58 6:1.58
5|Reis Langkornreis Parboiled|kg|1:1.99 0:2.19 2:1.99
5|Basmatireis Basmati|kg|0:2.99
5|Mehl Weizenmehl|kg|0:0.65 2:0.65
5|Zucker Raffinadezucker|kg|1:0.99
5|Salz Jodsalz|kg|4:0.58
5|Rapsöl|l|0:1.79 1:1.69
5|Sonnenblumenöl|l|2:1.79
5|Olivenöl|l|1:7.99
5|Haferflocken|kg|0:1.38
5|Müsli|kg|2:3.49
5|Mais Dosenmais Gemüsemais|kg|1:3.47
5|Kidneybohnen Bohnen|kg|0:3.29
5|Dosentomaten Tomatenstücke|kg|4:1.98
5|Thunfisch|kg|0:12.42
5|Linsen|kg|6:3.58
6|Eis Speiseeis Vanilleeis Schokoladeneis Eiscreme|l|0:2.49 2:2.29
6|Pizza Tiefkühlpizza TK-Pizza|kg|1:4.97 0:5.49
6|Pommes Fritten|kg|2:1.99
6|Fischstäbchen|kg|0:5.53
6|Rahmspinat Spinat|kg|4:2.20
6|Tiefkühlgemüse TK-Gemüse|kg|5:2.49
7|Wasser Mineralwasser Sprudel|l|0:0.19 1:0.19 2:0.19
7|Apfelsaft|l|0:1.49 1:1.49
7|Orangensaft|l|2:2.49
7|Cola Pepsi Coca-Cola CocaCola|l|1:0.59 0:0.65 2:0.59
7|Limonade Fanta Sprite|l|0:0.59
7|Kaffee Filterkaffee Röstkaffee|kg|0:11.98 1:11.98
7|Tee|kg|4:24.75
7|Bier Pils Kölsch|l|5:0.98 0:1.18
7|Wein Rotwein Weißwein|l|1:3.32 0:3.99
8|Schokolade Vollmilchschokolade Tafelschokolade|kg|0:12.90 1:11.90 2:11.90 3:12.90 4:12.90 5:11.90 6:12.90
8|Chips Kartoffelchips|kg|0:7.93 2:7.27
8|Kekse Keks Butterkekse|kg|4:4.95
8|Fruchtgummi Gummibärchen|kg|1:4.95
8|Erdnüsse|kg|0:4.95
8|Salzstangen|kg|6:3.96"""
PRODUCTS = {}
SEED = []
for line in CATALOG.splitlines():
    d, words, unit, values = line.split("|")
    title = words.split()[0]
    PRODUCTS[title] = (DEPTS[int(d) - 1], unit, {norm(w) for w in words.split()})
    for item in values.split():
        i, v = item.split(":")
        brand = [
            "ja!",
            "ALDI Eigenmarke",
            "Lidl Eigenmarke",
            "Netto Eigenmarke",
            "Gut & Günstig",
            "K-Classic",
            "Penny Eigenmarke",
        ][int(i)]
        if d == "1":
            brand = "Standardware"
        if title in ("Milch", "Quark", "Joghurt", "Butter", "Käse", "Sahne"):
            brand = {"1": "Milsani", "2": "Milbona"}.get(i, brand)
        if title == "Mais" and i == "1":
            brand = "Beste Ernte"
        if title == "Cola" and i == "1":
            brand = "River Cola"
        SEED.append((title, CHAINS[int(i)], brand, unit, float(v)))

GROUPS = {
    "geflügel": "Hähnchen Pute Ente Gans",
    "milchprodukte": "Milch Joghurt Quark Käse Butter Sahne Mozzarella Frischkäse",
    "öl": "Rapsöl Sonnenblumenöl Olivenöl",
    "konserven": "Mais Kidneybohnen Dosentomaten Thunfisch",
    "säfte": "Apfelsaft Orangensaft",
    "softdrinks": "Cola Limonade",
    "fisch": "Lachs Forelle Thunfisch Fischstäbchen",
    "fleisch": "Hähnchen Pute Ente Gans Rinderfilet Hackfleisch Schweineschnitzel",
    "wurst": "Salami Bratwurst Schinken",
    "obst": "Bananen Äpfel Birnen Zitronen Orangen Erdbeeren Trauben",
}
GROUPS["saft"] = GROUPS["säfte"]
for idx, term in enumerate(
    [
        "obst und gemüse",
        "molkerei",
        "fleisch und fisch",
        "backwaren",
        "vorrat",
        "tiefkühlkost",
        "getränke",
        "snacks",
    ]
):
    GROUPS[term] = " ".join(k for k, v in PRODUCTS.items() if v[0] == DEPTS[idx])


def normal(text):
    return re.sub(
        r"[^a-z0-9]+",
        " ",
        text.casefold().replace("ä", "ae").replace("ü", "ue").replace("ö", "oe"),
    ).strip()


# Sorte | Suchvarianten | Richtwert je Liter (Trockenware je kg bzw. Stück)
# | Beispielgebinde | Marken mit geschätztem Packungspreis, ohne Pfand.
DRINKS = """Alkoholfreies-Radler|Radler alkoholfrei,Alkoholfreies Radler|1.38|0.5 l|Gösser NaturRadler alkoholfrei:1.19
Alkoholfreier-Sekt|Alkoholfreier Sekt,Sekt alkoholfrei|4.65|0.75 l|Rotkäppchen Sekt alkoholfrei:4.99
Alkoholfreier-Wein|Alkoholfreier Wein,Wein alkoholfrei|4.65|0.75 l|Freixenet Weißwein alkoholfrei:6.49
Alkoholfreier-Mix|Mocktail,Mocktails,Virgin Cocktail|-|0.33 l|
Wasser|Mineralwasser,Sprudel,Tafelwasser,Quellwasser,Selters|0.19|1.5 l|Gerolsteiner:1.19,Apollinaris:1.29,Volvic:1.29,Vittel:1.19
Cola|Coca-Cola,CocaCola,Pepsi,Pepsi Max,Vita Cola,River Cola,Fritz-Kola|0.59|1.5 l|Coca-Cola:1.89,Pepsi:1.59,Vita Cola:1.69
Limonade|Limo,Limonaden,Orangenlimonade,Zitronenlimonade,Fanta,Sprite,Mirinda,7up|0.59|1.5 l|Fanta:1.89,Sprite:1.89
Cola-Mix|Spezi,Mezzo Mix,Paulaner Spezi,Colamix,Schwip Schwap|0.59|0.5 l|Spezi:0.99,Paulaner Spezi:1.09
Apfelschorle|Apfelsaftschorle|0.79|1 l|Lift Apfelschorle:1.59
Schorle|Fruchtschorle,Saftschorle,Johannisbeerschorle|0.99|1 l|aquaRömer Fruchtschorle:1.39
Bitter-Lemon|Bitter Lemon|0.89|1 l|Schweppes Bitter Lemon:1.99
Tonic|Tonic Water,Tonicwater|0.89|1 l|Schweppes Indian Tonic Water:1.99
Ginger-Ale|Ginger Ale|0.89|1 l|Schweppes Ginger Ale:1.99
Apfelsaft|Apfeldirektsaft|1.49|1 l|Hohes C Apfelsaft:2.79,Granini Apfelsaft:2.69
Orangensaft|O-Saft,Orangendirektsaft|2.49|1 l|Hohes C Orangensaft:3.49,Granini Orangensaft:3.29
Multivitaminsaft|Multivitamin,Multivitamin-Saft,Multisaft|1.49|1 l|Hohes C Multivitamin:2.79,Rauch Multivitaminsaft:2.49
Traubensaft|Traubendirektsaft|1.79|1 l|Rauch Traubensaft:2.69
Nektar|Fruchtnektar,Orangennektar,Bananennektar,Kirschnektar,Mangonektar,Maracujanektar,Nektare|1.39|1 l|Granini Bananennektar:2.49
Saft|Fruchtsaft,Direktsaft,Ananassaft,Tomatensaft,Kirschsaft|1.69|1 l|Rauch Ananassaft:2.79
Eistee|Eis Tee,Ice Tea,Iced Tea,Icetea,IceTea Pfirsich,Pfirsicheistee,Zitroneneistee,Fuze Tea,Fuzetea,Pfanner Eistee,Lipton|0.79|1.5 l|Fuze Tea:1.99,Lipton Ice Tea:1.99
Energy|Energy Drink,Energy Drinks,Energydrink,Energydrinks,Red Bull,Monster,Monster Energy,Effect,Booster,Kong Strong|1.56|250 ml|Red Bull:1.49,Effect:1.19
Kaffee|Filterkaffee,Röstkaffee,Kaffeepulver,Filter Kaffee|11.98|500 g|Jacobs Krönung:8.99,Melitta Auslese:7.99,Dallmayr Prodomo:9.49,Tchibo Feine Milde:8.99
Kaffeebohnen|Ganze Bohne,Ganze Bohnen,Caffè Crema,Cafe Crema,Kaffee Bohnen|13.99|1 kg|Lavazza Caffè Crema:19.99,Jacobs Kaffeebohnen:17.99
Kaffeepads|Kaffee Pads,Kaffeepad,Padkaffee,Senseo|0.11|16 Stück|Senseo Kaffeepads:3.49
Kaffeekapseln|Kaffee Kapseln,Kaffeekapsel,Kapselkaffee,Nespresso,Dolce Gusto|0.22|10 Stück|Lavazza Kaffeekapseln:3.99
Espresso|Espressobohnen,Espressopulver|15.99|1 kg|Lavazza Espresso:20.99
Instantkaffee|Löslicher Kaffee,Nescafé|29.95|200 g|Nescafé Gold:9.49
Tee|Teebeutel,Beuteltee,Teemischung,Teesortiment|24.75|50 g|
Schwarztee|Schwarzer Tee,Schwarz Tee,Schwarzertee,Darjeeling,Assam,Ceylon,English Breakfast,Schwarzteemischung,Black Tea|24.75|50 g|Meßmer Schwarztee:2.49
Grüntee|Grüner Tee,Grün Tee,Grünertee,Sencha,Japan Sencha,Gruntee,Green Tea,Jasmintee,Jasmin Tee,Gunpowder|29.75|50 g|
Pfefferminztee|Minztee,Pfefferminz,Pfefferminze,Pfefferminz Tee,Pfefferminze Tee,Minz Tee,Minze Tee|16.07|56 g|
Kamillentee|Kamillen Tee,Kamille Tee,Kamille|24.0|37.5 g|
Fencheltee|Fenchel Tee|19.8|50 g|
Früchtetee|Fruchttee,Früchte Tee,Früchtetee Mischung,Früchteteemischung,Fruchtetee,Frucht Tee|25.8|50 g|Teekanne Früchtetee:2.49
Kräutertee|Kräuter Tee,Kräutermischung,Kräuterteemischung,Krautertee,Alpenkräutertee,Alpenkräuter Tee|29.75|40 g|Meßmer Kräutertee:2.39
Fenchel-Anis-Kümmel|Fenchel Anis Kümmel Tee,Fenchel Anis Kümmeltee,Fenchel Anis Kummel,Anis Fenchel Kümmel,Fenchel Kümmel Anis,Anis Kümmel Fenchel|-|50 g|
Hagebuttentee|Hagebutte,Hagebutten Tee,Hagebutte Tee,Hagebutte Hibiskus,Hagebutten|-|50 g|
Salbeitee|Salbei Tee,Salbei,Salbeiblättertee|-|50 g|
Rooibostee|Rooibos,Rooibos Tee,Roibusch,Roibusch Tee,Roibuschtee,Rotbusch,Rotbuschtee,Rotbusch Tee,Rotbusch Vanille,Rooibos Vanille,Rooibos Vanilla,Rooibuschtee,Rooibusch,Roibos,Roibostee,Redbush|-|50 g|
Chai|Chai Tee,Chaitee,Masala Chai,Chai Masala,Chai Gewürztee,Yogi Tea Classic|-|50 g|
Earl-Grey|Earl Grey Tee,Earlgrey,Earlgreytee,Earl Grey Schwarztee|-|50 g|
Waldbeerentee|Waldbeere,Waldbeeren,Waldbeer Tee,Waldbeere Tee,Waldbeeren Tee,Waldbeertee,Beeren Tee,Beerentee,Beerenmischung Tee|-|50 g|
Ingwer-Zitrone|Ingwer Zitrone Tee,Ingwer Zitronen Tee,Ingwer Zitronentee,Ingwer Zitrus,Zitrone Ingwer,Ingwer Zitrone,Ginger Lemon|-|50 g|
Ingwertee|Ingwer Tee,Ingwer Kurkuma Tee,Ingwer Orange Tee,Ingwer Lemon Tee|-|50 g|
Apfeltee|Apfel Tee,Apfel Zimt Tee,Türkischer Apfel,Apfel Zimt|-|50 g|
Hibiskustee|Hibiskus Tee,Hibiskus,Hibiskusblütentee|-|50 g|
Brennnesseltee|Brennesseltee,Brennnessel,Brennessel,Brennnessel Tee,Brennessel Tee|-|50 g|
Melissentee|Melissen Tee,Zitronenmelisse,Zitronenmelissentee,Melisse Tee|-|50 g|
Lindenblütentee|Lindenblüten Tee,Lindenblüten|-|50 g|
Kamille-Fenchel|Kamille Fenchel Tee,Fenchel Kamille Tee|-|50 g|
Zitronentee|Zitronen Tee,Zitrone Tee,Heiße Zitrone Tee|-|50 g|
Himbeertee|Himbeer Tee,Himbeere Tee,Himbeer Vanille,Himbeere Vanille,Heiße Liebe|-|50 g|
Erdbeertee|Erdbeer Tee,Erdbeere Tee,Erdbeere Sahne Tee|-|50 g|
Abendtee|Gute Nacht Tee,Schlaftee,Schlaf Tee,Entspannungstee,Beruhigungstee,Schlaf und Nerventee|-|50 g|
Erkältungstee|Erkältungs Tee,Hustentee,Hals und Rachen Tee,Bronchialtee,Winterkräutertee|-|50 g|
Magen-Darm-Tee|Magen Darm,Magentee,Magen Tee,Verdauungstee|-|50 g|
Weißtee|Weißer Tee,Weiß Tee,White Tea|-|50 g|
Mate-Tee|Matetee,Yerba Mate Tee|-|50 g|
Oolong|Oolong Tee,Oolongtee|-|50 g|
Wintertee|Winter Tee,Winterzauber Tee,Weihnachtstee,Winterapfel Tee|-|50 g|
Kakaopulver|Trinkschokolade,Backkakao,Kakaogetränkepulver,Nesquik|6.98|500 g|Nesquik:4.49
Kakao|Trinkkakao,Schokomilch,Kakaodrink,Kakaomilch|1.69|500 ml|Müllermilch Schoko:1.49
Bier|Lagerbier,Exportbier,Lager|0.98|0.5 l|Dortmunder Exportbier:0.89
Kölsch|Kölsches Bier,Koelsch|-|0.5 l|
Pils|Pilsener,Pilsner|0.98|0.5 l|Bitburger:1.09,Krombacher:1.09,Warsteiner:1.09,Veltins:1.09,Beck's:1.19
Helles|Hell,Hellbier,Münchner Hell|1.38|0.5 l|Augustiner:1.39,Tegernseer:1.49,Paulaner Helles:1.19
Weizenbier|Weizen,Hefeweizen,Weißbier,Hefe-Weißbier,Hefebier,Kristallweizen|1.38|0.5 l|Paulaner:1.19,Erdinger:1.19
Altbier|Alt,Düsseldorfer Alt|-|0.5 l|Diebels:1.09
Alkoholfreies-Bier|Bier alkoholfrei,Alkoholfreies Bier,Früh Sport,Gaffel Frei,Krombacher 0 0|1.18|0.5 l|Früh Sport:1.09,Gaffel Frei:1.09,Krombacher 0,0%:1.09
Radler|NaturRadler,Natur Radler,Alsterwasser,Gösser|1.18|0.5 l|Gösser NaturRadler:1.19,Krombacher Radler:1.09
Malzbier|Malztrunk,Karamalz,Vitamalz|1.38|0.5 l|Karamalz:1.09,Vitamalz:1.09
Wein|Tafelwein,Landwein|3.32|0.75 l|
Weißwein|Grauburgunder,Riesling,Chardonnay,Weißburgunder,Pinot Grigio,Sauvignon Blanc|3.99|0.75 l|Doppio Passo Grillo Weißwein:6.99,Blanchet Chardonnay:4.49
Rotwein|Dornfelder,Merlot,Primitivo,Spätburgunder,Cabernet Sauvignon,Shiraz|3.99|0.75 l|Doppio Passo Primitivo:6.99,Blanchet Merlot:4.49
Rosé|Rosewein,Roséwein,Rosé Wein|3.99|0.75 l|Blanchet Rosé:4.49
Sekt|Schaumwein,Winzersekt,Cava|4.65|0.75 l|Rotkäppchen Sekt:4.99,Mumm:6.99,Freixenet:6.99,Henkell:6.49
Prosecco|Prosecco Spumante,Prosecco Frizzante|5.99|0.75 l|Scavi & Ray:9.99
Champagner|Champagne|26.65|0.75 l|Moët & Chandon:49.99
Glühwein|Winzerglühwein,Glüh Wein|2.49|1 l|Christkindles Glühwein:3.99
Wodka|Vodka|9.99|0.7 l|Absolut:14.99,Gorbatschow:9.99,Three Sixty:14.99
Gin|Dry Gin,London Dry|11.41|0.7 l|Bombay Sapphire:21.99,Tanqueray:19.99,Gordon's:13.99,Hendrick's:34.99
Rum|Brauner Rum,Weißer Rum,Spiced Rum|11.41|0.7 l|Bacardi:14.99,Havana Club:15.99,Captain Morgan:14.99
Whisky|Whiskey,Scotch,Bourbon,Single Malt|12.84|0.7 l|Jack Daniel's:22.99,Jim Beam:15.99,Ballantine's:14.99,Johnnie Walker Red Label:16.99
Tequila|Tequila Blanco,Tequila Gold|17.13|0.7 l|Sierra:16.99
Korn|Kornbrand|8.56|0.7 l|Oldesloer Korn:8.49
Doppelkorn|Doppel Korn|9.99|0.7 l|Nordhäuser Doppelkorn:9.99
Kräuterlikör|Kräuterbitter,Amaro,Kräuter Likör|9.99|0.7 l|Jägermeister:14.99,Ramazzotti:13.99,Averna:15.99
Sahnelikör|Creamlikör,Irish Cream,Sahne Likör|9.99|0.7 l|Baileys:15.99
Fruchtlikör|Pfirsichlikör,Kirschlikör,Feigenlikör,Frucht Likör|9.99|0.7 l|Kleiner Feigling:10.99
Kaffeelikör|Kaffee Likör|12.84|0.7 l|Kahlúa:16.99
Minzlikör|Pfefferminzlikör,Pfeffi|8.56|0.7 l|Berliner Luft:8.99
Eierlikör|Eier Likör|11.41|0.7 l|Verpoorten Eierlikör:16.99
Aperitif|Bitterlikör,Aperitivo|9.99|0.7 l|Aperol:14.99,Campari:15.99
Weinaperitif|Wein-Aperitif|-|0.75 l|Lillet:15.99
Likör|Liqueur,Amaretto|9.99|0.7 l|Disaronno Amaretto:17.99
Longdrink|Dosenlongdrink,Longdrinks,Whisky Cola,Whiskey Cola,Bourbon Cola,Rum Cola,Gin Tonic,Gin and Tonic,Gin mit Tonic,Vodka Lemon,Wodka Lemon,Cuba Libre,Jack Daniels Cola,Bacardi Razz|5.42|330 ml|Jack Daniel's & Cola:2.99,Bacardi Razz:2.99,Gordons Gin Tonic:2.99
Cocktail|Cocktails,Mojito,Piña Colada,Margarita|5.42|330 ml|Bacardi Mojito:2.99
Hugo|Hugo Cocktail|3.32|0.75 l|Käfer Hugo:4.49
Spritz|Aperitivo Spritz,Aperol Spritz,Lillet Wild Berry|4.65|0.2 l|Aperol Spritz:2.99"""

# Kosten pro Verpackung in Cent. Marken sind keine Filial- oder Bestandszusagen.
PACKS = []
DRINK_ALIASES = {}
BRANDS = {}


@lru_cache(maxsize=16384)
def drinkkey(s):
    s = re.sub(r"(?<=\d)\s*[x×]\s*(?=\d)", " x ", s, flags=re.I)
    s = s.casefold().replace("’", "'").replace("'", "")
    for src, dst in (("é", "e"), ("è", "e"), ("ë", "e"), ("ú", "u"), ("ñ", "n")):
        s = s.replace(src, dst)
    s = re.sub(r"(?<=\d)(?=ml\b|cl\b|l\b)", " ", s)
    return normal(s)


def pack(k, name, size, price):
    PACKS.append((k, name, size, round(100 * float(price))))
    BRANDS[drinkkey(name)] = k


# Preisbeispiele in Cent, ohne Pfand. None bedeutet ausschließlich
# Kategorievergleich, keine Aussage zum Sortiment dieser Brauerei.
KOELSCH_SIZES = ("0,5 l", "20 x 0,5 l", "24 x 0,33 l")
KOELSCH = {
    "Reissdorf": (109, 1899, 1849),
    "Früh": (109, 1899, 1849),
    "Gaffel": (109, 1899, 1849),
    "Gilden": None,
    "Sion": None,
    "Dom": None,
    "Küppers": None,
    "Sünner": None,
    "Peters": (109, 1849, 1799),
    "Mühlen": (119, 1999, 1949),
    "Päffgen": None,
    "Zunft": (99, 1799, 1749),
    "Kurfürsten": None,
    "Garde": None,
    "Hellers": None,
    "Schreckenskammer": None,
    "Richmodis": None,
}
KOELSCH_MEDIAN = tuple(
    round(median(values)) for values in zip(*(p for p in KOELSCH.values() if p))
)
KOELSCH_GENERIC = {b + " Kölsch" for b, p in KOELSCH.items() if not p}


def register_drinks():
    for line in DRINKS.splitlines():
        k, terms, rate, size, examples = line.split("|")
        aliases = [k, *terms.split(",")]
        DRINK_ALIASES[k] = aliases
        unit = (
            "kg"
            if size.endswith((" g", " kg"))
            else "Stück"
            if size.endswith("Stück")
            else "l"
        )
        if k not in PRODUCTS and rate != "-":
            # Generische Einstiegspreise bleiben unabhängig von einer konkreten Filiale.
            SEED.append((k, "*", "Einstiegspreis", unit, float(rate)))
            own = {
                "Energy": (2, "Kong Strong"),
                "Eistee": (2, "Freeway"),
                "Cola-Mix": (2, "Freeway"),
                "Apfelschorle": (0, "ja!"),
                "Multivitaminsaft": (2, "Solevita"),
                "Traubensaft": (2, "Solevita"),
                "Nektar": (2, "Solevita"),
                "Kaffeebohnen": (1, "Barissimo"),
                "Kaffeepads": (1, "Barissimo"),
                "Kaffeekapseln": (1, "Barissimo"),
                "Espresso": (1, "Barissimo"),
                "Kakaopulver": (0, "ja!"),
                "Kakao": (2, "Milbona"),
                "Pils": (2, "Perlenbacher"),
                "Weizenbier": (2, "Perlenbacher"),
                "Alkoholfreies-Bier": (2, "Perlenbacher"),
                "Radler": (2, "Perlenbacher"),
                "Gin": (2, "Hortus"),
                "Whisky": (2, "Queen Margot"),
                "Wodka": (2, "Rachmaninoff"),
            }
            if k in own:
                index, label = own[k]
                SEED.append((k, CHAINS[index], label, unit, float(rate)))
                if label not in {"ja!", "Milbona", "Freeway", "Solevita"}:
                    BRANDS.setdefault(drinkkey(label), k)
        PRODUCTS[k] = (DEPTS[6], unit, {norm(x) for x in aliases})
        for item in examples.replace("0,0%", "0.0%").split(","):
            if item:
                name, price = item.rsplit(":", 1)
                pack(k, name.replace("0.0%", "0,0%"), size, price)
    for i, brand, price in [
        (2, "Saskia", 0.19),
        (4, "Gut & Günstig", 0.19),
        (3, "Netto Eigenmarke", 0.19),
        (5, "K-Classic", 0.19),
        (6, "Penny Eigenmarke", 0.19),
    ]:
        SEED.append(("Wasser", CHAINS[i], brand, "l", price))
    for k, name, size, price in [
        ("Cola-Mix", "Mezzo Mix", "1.5 l", 1.89),
        ("Eistee", "Pfanner Eistee", "2 l", 2.29),
        ("Energy", "Monster Energy", "500 ml", 1.69),
        ("Energy", "Booster", "330 ml", 0.79),
        ("Energy", "Kong Strong", "250 ml", 0.39),
        ("Wasser", "Saskia", "1.5 l", 0.29),
        ("Orangensaft", "Solevita Orangensaft", "1 l", 2.49),
        ("Wasser", "ja! Mineralwasser", "1.5 l", 0.29),
        ("Cola", "River Cola", "1.5 l", 0.89),
    ]:
        pack(k, name, size, price)
    for brand, prices in KOELSCH.items():
        for size, cents in zip(KOELSCH_SIZES, prices or KOELSCH_MEDIAN):
            pack("Kölsch", brand + " Kölsch", size, cents / 100)
        BRANDS[drinkkey(brand)] = "Kölsch"
    for b in [
        "ja! Mineralwasser",
        "Saskia",
        "Gerolsteiner",
        "Apollinaris",
        "Volvic",
        "Vittel",
    ]:
        BRANDS[drinkkey(b)] = "Wasser"
    for b, price in [
        ("Saskia", 0.29),
        ("ja! Mineralwasser", 0.29),
        ("Gerolsteiner", 1.19),
    ]:
        for style in ["still", "medium", "classic"]:
            pack("Wasser", b + " " + style, "1.5 l", price)
    for b, price in [
        ("Riesling", 4.99),
        ("Grauburgunder", 5.49),
        ("Chardonnay", 4.99),
        ("Dornfelder", 4.49),
        ("Merlot", 4.99),
        ("Primitivo", 5.99),
        ("Rosé", 4.49),
    ]:
        for style in ["trocken", "halbtrocken", "lieblich"]:
            k = (
                "Weißwein"
                if b in ["Riesling", "Grauburgunder", "Chardonnay"]
                else "Rosé"
                if b == "Rosé"
                else "Rotwein"
            )
            pack(k, b + " " + style, "0.75 l", price)
    for k, names in {
        "Saft": "Hohes C,Granini,Rauch,Solevita",
        "Kaffee": "Jacobs,Melitta,Dallmayr,Tchibo,Lavazza",
        "Whisky": "Johnnie Walker",
        "Sekt": "Rotkäppchen",
        "Wodka": "Absolut Vodka",
        "Kölsch": "Reißdorf",
        "Longdrink": "Jack Daniel's Cola,Bacardi Cola",
    }.items():
        for name in names.split(","):
            BRANDS[drinkkey(name)] = k


register_drinks()
# 25er-Vergleichspreise in Cent. Modellwerte, keine Filial- oder Bestandsmeldungen.
TEA_CHAINS = {
    "REWE": ("ja!", 89),
    "EDEKA": ("Gut & Günstig", 99),
    "ALDI SÜD": ("Westcliff", 85),
    "Lidl": ("Lord Nelson", 85),
    "Netto": ("Netto Eigenmarke", 89),
    "Penny": ("Penny Eigenmarke", 89),
    "Kaufland": ("K-Classic", 89),
}
TEA_KINDS = (
    "Pfefferminztee",
    "Kamillentee",
    "Fencheltee",
    "Kräutertee",
    "Früchtetee",
    "Schwarztee",
    "Grüntee",
    "Fenchel-Anis-Kümmel",
    "Hagebuttentee",
    "Salbeitee",
    "Rooibostee",
    "Chai",
    "Earl-Grey",
    "Waldbeerentee",
    "Ingwer-Zitrone",
    "Ingwertee",
    "Apfeltee",
    "Hibiskustee",
    "Brennnesseltee",
    "Melissentee",
    "Lindenblütentee",
    "Kamille-Fenchel",
    "Zitronentee",
    "Himbeertee",
    "Erdbeertee",
    "Abendtee",
    "Erkältungstee",
    "Magen-Darm-Tee",
    "Weißtee",
    "Mate-Tee",
    "Oolong",
    "Wintertee",
)
TEA_RANGE = frozenset((*TEA_KINDS, "Eistee"))
for chain, label in zip(
    CHAINS,
    (
        "ja!",
        "ALDI Eigenmarke",
        "Freeway",
        "Netto Eigenmarke",
        "Gut & Günstig",
        "K-Classic",
        "Penny Eigenmarke",
    ),
):
    if chain != "Lidl":  # Freeway ist bereits in register_drinks enthalten.
        SEED.append(("Eistee", chain, label, "l", 0.79))
for tea_kind in TEA_KINDS:
    for chain, (brand, cents) in TEA_CHAINS.items():
        SEED.append((tea_kind, chain, brand, "25 Beutel", cents / 100))

# Produktseiten enthalten die Größe, der Preis hängt vom Standort ab.
TEA_WEIGHTS = {
    ("Pfefferminztee", "REWE", "ja!"): (
        56,
        "https://www.rewe.de/shop/p/ja-pfefferminztee-56g-25-beutel/546040",
    ),
    ("Kamillentee", "REWE", "ja!"): (
        37.5,
        "https://www.rewe.de/shop/p/ja-kamillentee-37-5g-25-beutel/546026",
    ),
}

# Lieferangebote bleiben getrennt von Prospekten und Ladenpreisen.
TEA_PAGES = {
    "rewe-sofort-lieferung-neustadt-sued/items/tee-84": ("REWE", "Salierring 47-53"),
    "edeka-heyssel/items/fruchte-krautertee-77": ("EDEKA", "Hohenstaufenring 28"),
    "edeka-heyssel/items/schwarz-gruntee-76": ("EDEKA", "Hohenstaufenring 28"),
}
TEA_SITE = "https://wolt.com/de/deu/cologne/venue/"
TEA_ITEMS = {
    "8177640b3d04383d73ffeab8": (
        "Pfefferminztee",
        "REWE Bio Pfefferminztee 30g, 20 Beutel",
        20,
        30,
        0,
        99,
    ),
    "519357862d8ae227c6a9212d": (
        "Pfefferminztee",
        "EDEKA Bio Pfefferminz Tee 20 Stück, 40 g",
        20,
        40,
        1,
        179,
    ),
    "b6e8481c402bce548f1b5a96": (
        "Kamillentee",
        "Gut & Günstig Kamille 25 Stück, 37 g",
        25,
        37,
        1,
        99,
    ),
    "11c886f1ff460a3543d91598": (
        "Fencheltee",
        "Gut & Günstig Fencheltee, 25 x 3 g",
        25,
        75,
        1,
        139,
    ),
    "25f99c4cb2650d2843d27c73": (
        "Grüntee",
        "EDEKA Bio Grüner Tee 25 Stück, 50 g",
        25,
        50,
        2,
        189,
    ),
}


def tea_delivery(html, path):
    shop, _, section = path.split("/")
    street = TEA_PAGES[path][1]
    if '"streetAddress":"' + street + '"' not in html:
        return []
    data = json.loads(html.split('class="query-state">', 1)[1].split("</script>", 1)[0])
    rows = []
    for query in data["queries"]:
        if query["queryKey"][:4] != ["venue-assortment", "category", shop, section]:
            continue
        for page in query["state"]["data"]["pages"]:
            for item in page["items"]:
                key = item.get("id")
                if key not in TEA_ITEMS:
                    continue
                _, title, _, _, index, _ = TEA_ITEMS[key]
                if tuple(TEA_PAGES)[index] != path or item.get("name") != title:
                    continue
                price = item.get("price")
                if (
                    type(price) == int
                    and 0 < price < 10000
                    and not item.get("disabled_info")
                ):
                    rows.append((key, price))
    return rows


def update_tea(path):
    response = requests.get(TEA_SITE + path, timeout=6)
    response.raise_for_status()
    return tea_delivery(response.content.decode("utf-8"), path)


def tea_packs(db, auswahl):
    packs = {}
    for k, c, b, p, source, stamp in db.execute(
        "SELECT produkt,kette,marke,preis,quelle,stand FROM koeln_referenz WHERE einheit='25 Beutel' OR (produkt='Eistee' AND einheit='l')"
    ):
        if k not in TEA_RANGE or c not in auswahl:
            continue
        dist, ziel = auswahl[c]
        if dist > RADIUS:
            continue
        packs.setdefault(k, []).append(
            (round(p * 100), dist, c, b, ziel, source, stamp)
        )
    for options in packs.values():
        options.sort()
    return packs


def tea_prices(db, requested, packs, start, today):
    if not requested:
        return
    delivery = []
    for key, cent, stamp in db.execute(
        "SELECT id,cent,stand FROM tee_lieferpreise ORDER BY cent"
    ):
        if key not in TEA_ITEMS:
            continue
        kind, title, count, grams, index, _ = TEA_ITEMS[key]
        if kind not in requested:
            continue
        path = tuple(TEA_PAGES)[index]
        chain, street = TEA_PAGES[path]
        store = next((f for f in FILIALEN if f[:2] == (chain, street)), None)
        if not store:
            continue
        dist = haversine(start, store[3:])
        if dist <= RADIUS:
            delivery.append((kind, title, cent, count, grams, stamp, path, store, dist))
    if delivery:
        st.subheader("Tee · lokale Lieferpreise")
        st.caption(
            "Wolt-Preise zum angegebenen Abrufdatum. Im Laden können Preis und Verfügbarkeit abweichen. Ohne Liefergebühren und nicht in der Einkaufssumme."
        )
        for kind, title, cent, count, grams, stamp, path, store, dist in delivery:
            chain, street, plz, y, x = store
            when = date.fromisoformat(stamp)
            age = "Letzter bekannter Preis · " if (today - when).days > 7 else ""
            with st.container(border=True):
                st.write(f"**{title} · {euro(cent)}**")
                st.caption(f"{chain} · {street}, {plz} Köln · {dist:.1f} km Luftlinie")
                st.caption(
                    f"{cent / count:.2f} ct/Beutel".replace(".", ",")
                    + f" · {euro(cent * 1000 / grams)}/kg · {age}[Wolt · {when:%d.%m.%Y}]({TEA_SITE + path})"
                )
                tea_routes(start, y, x)
    kinds = sorted(requested & packs.keys())
    if not kinds:
        return
    st.subheader("Tee · Eigenmarken im Umkreis")
    st.caption(
        "Modellpreise der jeweiligen Kette für 25 Beutel, bei Eistee für 1 Liter. Für Spezialsorten gilt derselbe Vergleichswert wie für Standardtee. Sorten und Packungsgrößen können je nach Kette abweichen. Die Adressen zeigen die jeweils nächste Filiale der Kette. Richtwerte bestätigen weder Regalpreis noch Bestand und zählen nicht zur Summe."
    )
    for k in kinds:
        options = packs[k]
        cent, dist, c, b, target, source, stamp = options[0]
        size = "1 Liter" if k == "Eistee" else "25 Beutel"
        st.success(f"{k.replace('-', ' ')} · {b} bei {c} · ca. {euro(cent)} für {size}")
        st.caption(
            f"{target[0]}, {target[1]} Köln · {dist:.1f} km Luftlinie · {source} {stamp or ''}"
        )
        tea_routes(start, *target[2:])
        with st.expander(f"{k} · {len(options)} Ketten vergleichen"):
            for price, d, chain, brand, ziel, src, day in options:
                st.write(f"**{chain} · {brand} · ca. {euro(price)}**")
                st.caption(f"{ziel[0]}, {ziel[1]} Köln · {d:.1f} km Luftlinie")
                detail = f"{price / 25:.2f} ct/Beutel".replace(".", ",")
                if k == "Eistee":
                    detail = f"{euro(price)}/l"
                if (k, chain, brand) in TEA_WEIGHTS:
                    grams, url = TEA_WEIGHTS[k, chain, brand]
                    detail += (
                        f" · {euro(price * 1000 / grams)}/kg · [Packungsgröße]({url})"
                    )
                st.caption(f"{detail} · {src} {day or ''}")


def tea_routes(start, lat, lon):
    zielpunkt = dict(lat=lat, lon=lon)
    st.html(f"""<div class="wege"><a href="{route(start, zielpunkt, "transit")}" target="_blank" rel="noopener noreferrer">Mit Bus &amp; Bahn (VRS / ÖPNV)</a>
    <a href="{route(start, zielpunkt, "walking")}" target="_blank" rel="noopener noreferrer">Zu Fuß / Auto</a></div>""")


BEER = "Bier Kölsch Pils Helles Weizenbier Altbier Alkoholfreies-Bier Radler Malzbier Alkoholfreies-Radler"
WINE = "Wein Weißwein Rotwein Rosé Glühwein Alkoholfreier-Wein"
SPARKLING = "Sekt Prosecco Champagner Alkoholfreier-Sekt"
SPIRITS = "Wodka Gin Rum Whisky Tequila Korn Doppelkorn"
LIQUEURS = "Likör Kräuterlikör Fruchtlikör Sahnelikör Kaffeelikör Minzlikör Eierlikör Aperitif Weinaperitif"
MIX = "Longdrink Cocktail Hugo Spritz"
SOFT = "Cola Cola-Mix Limonade Apfelschorle Schorle Bitter-Lemon Tonic Ginger-Ale Eistee Energy"
JUICE = "Saft Apfelsaft Orangensaft Traubensaft Multivitaminsaft Nektar"
COFFEE = "Kaffee Kaffeebohnen Kaffeepads Kaffeekapseln Espresso Instantkaffee"
DG = {}


def drink_group(terms, values):
    for term in terms.split(","):
        DG[drinkkey(term)] = frozenset(values.split())


for key, aliases in DRINK_ALIASES.items():
    for alias in aliases:
        drink_group(alias, key)
drink_group("Getränke,Getränk", " ".join(DRINK_ALIASES))
drink_group("Bier,Biere,Biermischgetränke", BEER)
drink_group("Wein,Weine", WINE)
drink_group("Sekt,Schaumwein,Schaumweine", SPARKLING)
drink_group("Spirituosen,Spirituose,Schnaps,Schnäpse", SPIRITS + " " + LIQUEURS)
drink_group("Likör,Liköre", LIQUEURS)
drink_group("Longdrink,Longdrinks,Cocktail,Cocktails,Fertigmix", MIX)
drink_group("Softdrink,Softdrinks", SOFT)
drink_group(
    "Limo,Limonade,Limonaden", "Limonade Cola-Mix Bitter-Lemon Tonic Ginger-Ale"
)
drink_group("Cola", "Cola Cola-Mix")
drink_group("Schorle,Schorlen", "Schorle Apfelschorle")
drink_group("Saft,Säfte,Fruchtsaft,Fruchtsäfte", JUICE)
drink_group("Kaffee", COFFEE)
drink_group("Tee,Tees,Teesorten", "Tee Eistee " + " ".join(TEA_KINDS))
drink_group(
    "Teebeutel,Beuteltee,Teemischung,Teesortiment", "Tee " + " ".join(TEA_KINDS)
)


def tea_family(parent, children):
    for alias in DRINK_ALIASES[parent]:
        if drinkkey(alias) in {
            drinkkey(parent),
            drinkkey(parent.replace("tee", " tee")),
            "schwarzer tee",
            "schwarzertee",
            "fruchttee",
            "frucht tee",
            "fruchtetee",
            "krautertee",
        }:
            drink_group(alias, parent + " " + children)


tea_family(
    "Kräutertee",
    "Pfefferminztee Kamillentee Fencheltee Fenchel-Anis-Kümmel Salbeitee Brennnesseltee Melissentee Lindenblütentee Kamille-Fenchel Ingwertee Ingwer-Zitrone Abendtee Erkältungstee Magen-Darm-Tee",
)
tea_family(
    "Früchtetee",
    "Apfeltee Hagebuttentee Hibiskustee Waldbeerentee Himbeertee Erdbeertee Zitronentee Wintertee",
)
tea_family("Schwarztee", "Earl-Grey")
tea_family("Fencheltee", "Fenchel-Anis-Kümmel Kamille-Fenchel")
tea_family("Ingwertee", "Ingwer-Zitrone")
drink_group("Kakao", "Kakao Kakaopulver")
drink_group("Korn", "Korn Doppelkorn")
drink_group(
    "Alkoholfreies Bier,Bier alkoholfrei,Bier 0 0",
    "Alkoholfreies-Bier Alkoholfreies-Radler",
)
drink_group(
    "Alkohol,Alkoholische Getränke",
    " ".join([BEER, WINE, SPARKLING, SPIRITS, LIQUEURS, MIX]),
)
drink_group(
    "Alkoholfrei,Alkoholfreie Getränke",
    SOFT
    + " Wasser "
    + JUICE
    + " "
    + COFFEE
    + " Tee "
    + " ".join(TEA_KINDS)
    + " Kakao Kakaopulver Alkoholfreies-Bier Alkoholfreies-Radler Alkoholfreier-Wein Alkoholfreier-Sekt",
)
drink_group("Wasser still,Stilles Wasser,Medium Wasser,Classic Wasser", "Wasser")
drink_group("Wasser", "Wasser")
drink_group("Radler", "Radler Alkoholfreies-Radler")
DG["alkoholfrei"] |= {"Alkoholfreier-Mix"}
DG["alkoholfreie getraenke"] = DG["alkoholfrei"]
for word in ("alkohol", "alkoholische getraenke"):
    DG[word] -= DG["alkoholfrei"] | {"Malzbier"}
drink_group("Wein trocken,Wein lieblich,Wein halbtrocken", WINE)


# Mehrwortbegriffe vor Marken einordnen, z.B. Gin Tonic und Paulaner Spezi.
def drink_pattern(terms):
    alternatives = sorted(set(terms) - {""}, key=lambda t: (-len(t), t))
    return re.compile(r"\b(?:" + "|".join(re.escape(t) for t in alternatives) + r")\b")


# Dieselbe Markenliste gilt für PDF, Webangebote und gespeicherte Artikel.
KOELSCH_TERMS = set(KOELSCH) | {"Kölsch", "Reißdorf"}
KOELSCH_TERMS |= {drinkkey(term) for term in KOELSCH_TERMS}
KOELSCH_RE = drink_pattern({drinkkey(term) for term in KOELSCH_TERMS})

DTYPE = {drinkkey(term): k for k, terms in DRINK_ALIASES.items() for term in terms}
DRE = drink_pattern(DTYPE)
BRE = drink_pattern(BRANDS)
FREE = re.compile(
    r"\b(?:alkoholfrei(?:e|er|es|en|em)?|alkoholfreies|ohne alkohol|null komma null|0 0)\b"
)
FOOD_HINT = drink_pattern(
    "rumkugeln schokolade pralinen praline eis eiscreme kuchen torte bonbons kekse butter joghurt quark ribs steak bratwurst fleisch saucen sauce brot filet salami schinken fruchtgummi".split()
)
MIX_RE = re.compile(
    r"\b(?:jack daniels|jim beam|bacardi|captain morgan|whisk[e]?y|rum|havana club|bourbon) (?:and |mit )?(?:coca )?cola\b|\bgin (?:and |mit )?tonic\b"
)


@lru_cache(maxsize=8192)
def beverage(s):
    if has(s, "eis tee"):
        return "Eistee"
    if re.search(
        r"\b(?:zahnpasta|kaugummi|mundwasser|bonbon|oel|shampoo|seife|sirup|pralinen|likoer|pflanze|extrakt|gewuerz)\b",
        s,
    ) and re.search(r"\b(?:pfefferminz|pfefferminze|kamille)\b", s):
        return None
    if FOOD_HINT.search(s) or has(s, "mehl") or has(s, "weizen nudeln"):
        return None
    if has(s, "bacardi razz") and (
        has(s, "rum") or has(s, "spirituose") or has(s, "original")
    ):
        return "Rum"
    if has(s, "kakao pulver"):
        return "Kakaopulver"
    if MIX_RE.search(s):
        return "Alkoholfreier-Mix" if FREE.search(s) else "Longdrink"
    types = [DTYPE[m[0]] for m in DRE.finditer(s)]
    brands = [BRANDS[m[0]] for m in BRE.finditer(s)]
    if not (types or brands):
        return None

    choices = types + brands
    if "Eistee" in choices:
        return "Eistee"
    if any(t in TEA_KINDS for t in types):
        if re.search(
            r"\b(?:sirup|saft|limonade|schorle|wasser|bonbon|kaugummi|zahnpasta|shampoo|seife|duschgel|creme|pflanze|gewuerz|marmelade|konfituere|likoer|oel|shot|shots|smoothie|eisteepulver|latte)\b",
            s,
        ):
            return next((t for t in choices if t not in TEA_RANGE and t != "Tee"), None)
        for t in reversed(TEA_KINDS):
            if t in types:
                return t
    if "Alkoholfreies-Radler" in choices or (FREE.search(s) and "Radler" in choices):
        return "Alkoholfreies-Radler"
    if FREE.search(s) or "Alkoholfreies-Bier" in choices:
        for k in choices:
            if k in BEER.split():
                return (
                    "Alkoholfreies-Radler"
                    if "Radler" in choices
                    else "Alkoholfreies-Bier"
                )
            if k in SPARKLING.split():
                return "Alkoholfreier-Sekt"
            if k in WINE.split():
                return "Alkoholfreier-Wein"
            if k in (SPIRITS + " " + MIX + " " + LIQUEURS).split():
                return "Alkoholfreier-Mix"
    if "Alkoholfreier-Mix" in choices:
        return "Alkoholfreier-Mix"
    for k in (
        "Spritz",
        "Hugo",
        "Longdrink",
        "Cocktail",
        "Radler",
        "Malzbier",
        "Cola-Mix",
        "Eistee",
        "Energy",
        "Kaffeekapseln",
        "Kaffeepads",
        "Kakaopulver",
        "Kaffeelikör",
        "Kräuterlikör",
        "Sahnelikör",
        "Fruchtlikör",
        "Sekt",
        "Prosecco",
        "Champagner",
        "Glühwein",
        "Rosé",
        "Nektar",
    ):
        if k in choices:
            return k
    generic = {"Bier", "Wein", "Saft", "Tee", "Kaffee", "Likör", "Limonade", "Aperitif"}
    if "Gin" in types and "Tonic" in types:
        return "Longdrink"
    if "Kakao" in types and "Kakaopulver" in types:
        return "Kakaopulver"
    for k in types:
        if k not in generic:
            return k
    for k in brands:
        if k not in generic:
            return k
    return choices[0]


@lru_cache(maxsize=2048)
def drink_targets(q):
    s = drinkkey(q)
    if s in DG:
        return DG[s]
    if s in ("trocken", "halbtrocken", "lieblich"):
        return frozenset(WINE.split())
    k = beverage(s)
    return {k} if k else set()


def drink_match(q, name, k):
    s = drinkkey(q)
    n = drinkkey(name)
    if not s:
        return False
    if (
        has(s, "koelsch")
        and k == "Alkoholfreies-Bier"
        and s != "koelsch"
        and not FREE.search(s)
        and not has(s, "frei")
        and not has(s, "sport")
    ):
        return False
    if k in TEA_KINDS and s in DG and not DG[s].isdisjoint(TEA_KINDS):
        return k in DG[s]
    if s in SPECIFIC:
        return k is not None and has(n, s)
    if s == "spezi":
        return has(n, "spezi")
    if s in {"cocacola", "coca cola"}:
        return has(n, "coca cola") or has(n, "cocacola")
    if s in {"fuzetea", "fuze tea"}:
        return has(n, "fuze tea") or has(n, "fuzetea")
    if s == "koelsch":
        return k == "Kölsch" or bool(KOELSCH_RE.search(n))
    if s in DG and s not in {
        "wein trocken",
        "wein halbtrocken",
        "wein lieblich",
        "wasser still",
        "stilles wasser",
        "medium wasser",
        "classic wasser",
    }:
        # Marken bleiben spezifisch, auch wenn sie in der Synonymliste stehen.
        if s not in BRANDS and s not in BRAND_ONLY:
            return k in DG[s]
    if not k:
        return False
    if k in TEA_KINDS:
        for alias in sorted(DRINK_ALIASES[k], key=len, reverse=True):
            term = drinkkey(alias)
            if has(s, term):
                extra = re.sub(r"\b" + re.escape(term) + r"\b", " ", s)
                return all(has(n, w) for w in extra.split())
    if (
        s
        in {
            "wasser still",
            "stilles wasser",
            "medium wasser",
            "classic wasser",
            "wein trocken",
            "wein halbtrocken",
            "wein lieblich",
        }
        and k not in DG[s]
    ):
        return False
    if FREE.search(s) and not k.startswith("Alkoholfrei") and not FREE.search(n):
        return False
    if s in BRANDS or s in BRAND_ONLY:
        return has(n, s)
    # Bei einer Kombination wie "Reissdorf Kölsch" darf der Markenname
    # allein im Prospekt stehen. Mengen und Zusätze bleiben Suchbedingungen.
    remaining = s
    if k in DRINK_ALIASES:
        if k.startswith("Alkoholfrei") and FREE.search(s):
            remaining = FREE.sub(" ", remaining)
            if k == "Alkoholfreies-Bier":
                remaining = re.sub(r"\bbier\b", " ", remaining)
        for group in (
            "bier",
            "wein",
            "kaffee",
            "saft",
            "sekt",
            "likoer",
            "spirituosen",
            "wasser",
            "energy drink",
        ):
            if k in DG[group] and has(remaining, group):
                remaining = re.sub(r"\b" + group + r"\b", " ", remaining)
        if k.startswith("Alkoholfrei"):
            remaining = FREE.sub(" ", remaining)
        for word in (
            drinkkey(k),
            "vodka" if k == "Wodka" else "",
            "whiskey" if k == "Whisky" else "",
        ):
            if word and word not in BRANDS:
                remaining = re.sub(r"\b" + re.escape(word) + r"\b", " ", remaining)
    if has(remaining, "stilles"):
        remaining = remaining.replace("stilles", "still")
    if re.search(r"\b\d+ x \d+", remaining):
        quantity = re.search(r"\b\d+ x \d+(?: \d+)?(?: (?:ml|cl|l))?", remaining)[0]
        if not has(n, quantity):
            return False
    return all(has(n, w) for w in remaining.split())


SPECIFIC = {
    drinkkey(x)
    for x in (
        "Grauburgunder",
        "Riesling",
        "Chardonnay",
        "Weißburgunder",
        "Pinot Grigio",
        "Sauvignon Blanc",
        "Dornfelder",
        "Merlot",
        "Primitivo",
        "Spätburgunder",
        "Cabernet Sauvignon",
        "Shiraz",
        "Cava",
        "Darjeeling",
        "Earl Grey",
        "Bourbon",
        "Scotch",
        "Single Malt",
        "London Dry",
        "Dry Gin",
        "Kirschlikör",
        "Pfirsichlikör",
        "Feigenlikör",
        "Kirschsaft",
        "Ananassaft",
        "Tomatensaft",
        "Orangennektar",
        "Kirschnektar",
        "Bananennektar",
        "Maracujanektar",
        "Mangonektar",
        "Mojito",
        "Gin Tonic",
        "Cuba Libre",
        "Orangenlimonade",
        "Zitronenlimonade",
        "Apfeldirektsaft",
        "Orangendirektsaft",
        "Malztrunk",
        "Johannisbeerschorle",
    )
}
BRAND_ONLY = {
    drinkkey(x)
    for x in (
        "Pepsi",
        "Pepsi Max",
        "Coca Cola",
        "CocaCola",
        "Fanta",
        "Sprite",
        "7up",
        "Mirinda",
        "Schwip Schwap",
        "Karamalz",
        "Vitamalz",
        "Fritz-Kola",
        "Fuze Tea",
        "Fuzetea",
        "Lipton",
        "Monster",
        "Effect",
        "Gösser",
        "Nespresso",
        "Senseo",
        "Dolce Gusto",
        "Nescafé",
        "Nesquik",
        "Pfeffi",
    )
}


ALCOHOL_GROUPS = set(
    (
        BEER + " " + WINE + " " + SPARKLING + " " + SPIRITS + " " + LIQUEURS + " " + MIX
    ).split()
)
PACKAGE_WORDS = re.compile(
    r"\b(?:kasten|kiste|kastenbier|flasche|einzelflasche|dose|einzeldose|einzeln)\b"
)


def pack_label(k, size):
    label = size.replace(".", ",").replace(" x ", " × ")
    if k == "Kölsch":
        return ("Kasten " if "×" in label else "Flasche/Dose ") + label
    return label


def package_matches(query, size):
    s = drinkkey(query)
    multiple = bool(re.search(r"\b\d+ x ", drinkkey(size)))
    if has(s, "kasten") or has(s, "kiste") or has(s, "kastenbier"):
        if not multiple:
            return False
    elif PACKAGE_WORDS.search(s) and multiple:
        return False
    amount = basis(query)
    if amount and amount != basis(size):
        return False
    return True


def pack_match(query, k, b, size):
    if not package_matches(query, size):
        return False
    key = PACKAGE_WORDS.sub(" ", drinkkey(query)).strip()
    if not key:
        return False
    if k == "Weizenbier":
        key = re.sub(r"\bweizen\b", "weizenbier", key)
    return drink_match(key, b + " " + size, k)


def reference_rows(db):
    return [
        tuple(r)
        for r in db.execute(
            "SELECT produkt,marke,gebinde,cent FROM getraenke_marken ORDER BY produkt,marke,cent"
        )
        if r[0] in PRODUCTS and basis(r[2])
    ]


def fallback_prices(query, rows):
    """Erst die gesuchte Marke, sonst Median pro Sorte und Gebinde."""
    categories = drink_targets(query) & ALCOHOL_GROUPS
    if not categories:
        return []
    direct = []
    grouped = {}
    s = " ".join(PACKAGE_WORDS.sub(" ", drinkkey(MENGE.sub("", query))).split())
    if "Wein" in categories and len(categories) == 1:
        categories = {"Wein", "Rotwein", "Weißwein", "Rosé"}
    for k, b, size, cent in rows:
        if k not in categories or not package_matches(query, size):
            continue
        if b not in KOELSCH_GENERIC:
            grouped.setdefault((k, size), []).append(cent)
        if pack_match(query, k, b, size) and (
            s not in DG or s in BRANDS or s in BRAND_ONLY or s in SPECIFIC
        ):
            direct.append((k, b, size, cent))
    if direct:
        return direct
    if not grouped:
        # Wenn das gewünschte Gebinde fehlt, Vergleichsgrößen explizit nennen.
        for k, b, size, cent in rows:
            if k in categories and b not in KOELSCH_GENERIC:
                grouped.setdefault((k, size), []).append(cent)
    # Generische Alkoholgruppen liefern höchstens eine Zeile je Sorte/Gebinde.
    return [
        (k, None, size, round(median(prices))) for (k, size), prices in grouped.items()
    ]


def price_lines(prices):
    for k, b, size, cent in prices:
        qty, unit = basis(size)
        label = b or k.replace("-", " ")
        yield (
            f"{label} · {pack_label(k, size)} · ca. {euro(cent)}"
            f" · {euro(cent / qty)}/{unit}"
        )


def show_fallbacks(hints):
    if not hints:
        return
    st.subheader("Getränke · Richtpreise")
    st.caption(
        "Für diese Suche liegen keine passenden Aktionspreise vor. Schätzwerte ohne Pfand, ohne Verfügbarkeitszusage und nicht in der Einkaufssumme."
    )
    for query, prices in hints.items():
        generic = all(not b or b in KOELSCH_GENERIC for _, b, _, _ in prices)
        with st.container(border=True):
            st.text(query)
            st.caption(
                "Kategorievergleich · keine bestätigten Markenpreise"
                if generic
                else "Markenrichtwerte"
            )
            if not any(package_matches(query, row[2]) for row in prices):
                st.caption(
                    "Für diese Größe sind nur andere Vergleichsgebinde hinterlegt."
                )
            for line in price_lines(prices):
                st.text(line)
            if has(drinkkey(query), "paeffgen"):
                st.caption(
                    "Päffgen · Die Gebinde dienen nur zum Vergleich mit anderen Kölsch-Marken."
                )


def drink_info(records, queries):
    queries = [w for w in queries if drink_targets(w)]
    if not queries:
        return
    rows = []
    for k, b, size, cent in records:
        if any(pack_match(w, k, b, size) for w in queries):
            qty, unit = basis(size)
            rows.append(
                {
                    "Sorte": k.replace("-", " "),
                    "Produkt": b,
                    "Gebinde": pack_label(k, size),
                    "Preis": euro(cent),
                    "Grundpreis": euro(cent / qty) + "/" + unit,
                    "Basis": "Kategorie" if b in KOELSCH_GENERIC else "Richtwert",
                }
            )
    if not rows:
        return
    with st.expander("Getränke · Marken und Gebinde"):
        st.caption(
            "Geschätzte Vergleichswerte ohne Pfand. Keine bestätigten Angebote oder Filialbestände. Die Gebinde sind Rechenbeispiele. Kaffee, Tee und Pulver je kg, Pads und Kapseln je Stück."
        )
        st.dataframe(rows, hide_index=True, width="stretch")
        if any("Kölsch" in drink_targets(w) for w in queries):
            st.caption(
                "Kölsch · 20 × 0,5 l = 10 l · 24 × 0,33 l = 7,92 l. Kategorie = Median der hinterlegten Kölsch-Richtwerte je Gebinde. Keine Angabe darüber, ob die jeweilige Brauerei dieses Gebinde verkauft."
            )


@lru_cache(maxsize=8192)
def category(text):
    drink = beverage(drinkkey(text))
    if drink:
        return drink
    s = norm(text)
    if has(s, "vollmilch schokolade") or has(s, "milka schokolade"):
        return "Schokolade"
    if has(s, "basmati") and has(s, "reis"):
        return "Basmatireis"
    if has(s, "milch reis") or has(s, "milch pulver"):
        return None
    hits = [
        (len(a.split()), s.rfind(a), k)
        for k, (dept, _, aliases) in PRODUCTS.items()
        if dept != DEPTS[6]
        for a in aliases
        if has(s, a)
    ]
    if hits:
        return max(hits)[2]
    return {
        "milka": "Schokolade",
        "chiquita": "Bananen",
        "barilla": "Nudeln",
        "cola": "Cola",
    }.get(s)


def targets(q):
    drinks = drink_targets(q)
    if drinks:
        return drinks
    s = norm(q)
    for k in GROUPS:
        if normal(k) == normal(s):
            s = k
    return set(GROUPS[s].split()) if s in GROUPS else {category(s)} - {None}


def matches(q, name, k):
    if k in DRINK_ALIASES or drinkkey(q) in DG:
        return drink_match(q, name, k)
    s = norm(q)
    if not s:
        return False
    if normal(s) in {normal(g) for g in GROUPS}:
        return k in targets(s) or has(normal(name), normal(q))
    if k in PRODUCTS and s in PRODUCTS[k][2]:
        return True
    return bool(normal(q)) and all(has(normal(name), w) for w in normal(q).split())


@contextmanager
def cache_db():
    con = sqlite3.connect(DB, timeout=8)
    try:
        with con:
            yield con
    finally:
        con.close()


def km(p, q):
    return haversine(p, q)


def inside(y, x):
    return 50.80 <= y <= 51.09 and 6.76 <= x <= 7.17


@st.cache_resource
def resources():
    return ThreadPoolExecutor(2), Lock(), {}, [0.0], Lock()


def locate(label):
    key = norm(label)
    if key == norm(START):
        return CENTER
    key = re.sub(r"^köln | köln$", "", key)
    if key in PLACES:
        return PLACES[key]
    if not key:
        return
    _, _, _, last, lock = resources()
    results = nominatim(
        "search",
        dict(
            q=label if has(norm(label), "köln") else label + ", Köln",
            countrycodes="de",
            viewbox="6.76,51.09,7.17,50.80",
            bounded=1,
            limit=5,
        ),
        last,
        lock,
    )
    for row in results:
        pos = float(row["lat"]), float(row["lon"])
        if inside(*pos) and "Köln" in row["address"].values():
            return pos


def nominatim(endpoint, params, last, lock):
    with lock:
        time.sleep(max(0, last[0] + 1.1 - time.monotonic()))
        last[0] = time.monotonic()
        result = requests.get(
            "https://nominatim.openstreetmap.org/" + endpoint,
            params=dict(format="jsonv2", addressdetails=1, **params),
            headers={
                "User-Agent": "KoelnPreisvergleich/1.0 (Streamlit Standortsuche)",
                "Accept-Language": "de",
            },
            timeout=5,
        )
        result.raise_for_status()
        return result.json()


def update(pos):
    y, x = pos
    query = f'[out:json][timeout:12];nwr["shop"~"^(supermarket|discount|convenience)$"](around:5900,{y},{x});out tags center;'
    res = requests.get(
        "https://overpass-api.de/api/interpreter",
        params={"data": query},
        headers={"User-Agent": "KoelnPreisvergleich/1.0"},
        timeout=(4, 16),
    )
    res.raise_for_status()
    payload = res.json()
    if payload.get("remark"):
        raise ValueError("Overpass")
    rows = [s for r in payload["elements"] if (s := store(r))]
    if not rows:
        raise ValueError("Keine Daten")
    with cache_db() as c:
        c.execute(
            "INSERT OR REPLACE INTO koeln_filialen_cache VALUES(?,?,?,?)",
            (*pos, time.time(), json.dumps(rows)),
        )


def nearby(origin):
    # Grobes Raster für den gemeinsamen Cache. Exakte Position bleibt in der Sitzung.
    cell = tuple(round(q, 2) for q in origin)
    with cache_db() as c:
        row = c.execute(
            "SELECT stand,daten FROM koeln_filialen_cache WHERE y=? AND x=?", cell
        ).fetchone()
    status = (
        "Offline-Auswahl"
        if not row
        else "OSM-Cache vom " + datetime.fromtimestamp(row[0]).strftime("%d.%m.%Y")
    )
    pending = False
    if not row or time.time() - row[0] > 86400:
        pool, lock, jobs, _, _ = resources()
        with lock:
            if cell not in jobs or time.time() - jobs[cell][0] > 300:
                jobs[cell] = time.time(), pool.submit(update, cell)
            job = jobs[cell][1]
        pending = not job.done()
        if not pending:
            if job.exception():
                status += " · Overpass nicht verfügbar"
            else:
                with cache_db() as c:
                    row = c.execute(
                        "SELECT stand,daten FROM koeln_filialen_cache WHERE y=? AND x=?",
                        cell,
                    ).fetchone()
                if row:
                    status = "OSM-Cache vom " + datetime.fromtimestamp(row[0]).strftime(
                        "%d.%m.%Y"
                    )
    selected = []
    backup = [(c, f"{s}, {p} Köln", y, x) for c, s, p, y, x in FILIALEN] + FALLBACK
    for chain, addr, y, x in json.loads(row[1]) if row else backup:
        dist = km(origin, (y, x))
        if dist > RADIUS:
            continue
        if not addr:
            addr = next(
                (
                    a
                    for k, a, b, l in backup
                    if chain == k and km((y, x), (b, l)) < 0.08
                ),
                "Adresse fehlt in OSM",
            )
        if any(
            chain == k
            and (
                km((y, x), (b, l)) < 0.06
                or (addr == a and addr != "Adresse fehlt in OSM")
            )
            for _, k, a, b, l in selected
        ):
            continue
        selected.append((dist, chain, addr, y, x))
    return sorted(selected), status, pending


def basis(menge):
    m = MENGE.search(menge or "")
    if not m or len(MENGE.findall(menge)) != 1:
        return None
    parts = re.fullmatch(
        r"(?:(\d+)\s*[x×]\s*)?(\d+(?:[.,]\d+)?)\s*-?\s*(\w+)", m[0].lower()
    )
    if not parts:
        return None
    count, qty, u = parts.groups()
    scale = {
        "kg": ("kg", 1),
        "g": ("kg", 1000),
        "l": ("l", 1),
        "liter": ("l", 1),
        "cl": ("l", 100),
        "ml": ("l", 1000),
        "stück": ("Stück", 1),
        "stk": ("Stück", 1),
        "er": ("Stück", 1),
        "beutel": ("Beutel", 1),
        "teebeutel": ("Beutel", 1),
        "filterbeutel": ("Beutel", 1),
    }
    if u not in scale:
        return None
    unit, div = scale[u]
    q = int(count or 1) * float(qty.replace(",", ".")) / div
    if 0 < q < 10000:
        return q, unit


def referenzen(db, auswahl):
    refs = {}
    for k, c, b, u, p, quelle, stand in db.execute(
        "SELECT * FROM koeln_referenz ORDER BY preis"
    ):
        if k not in PRODUCTS or PRODUCTS[k][1] != u:
            continue
        if c == "*":
            if auswahl and k not in refs:
                refs[k] = (p, c, b, float("inf"), None, quelle, stand)
            continue
        if c not in auswahl:
            continue
        dist, ziel = auswahl[c]
        if dist > RADIUS:
            continue
        if k not in refs or refs[k][1] == "*" or (p, dist) < (refs[k][0], refs[k][3]):
            refs[k] = (p, c, b, dist, ziel, quelle, stand)
    return refs


def vergleich(a, refs, packs=None):
    k = a["gruppe"] = category(a["produkt"])
    a["grund"] = None
    a["warnung"] = ""
    q = basis(a["menge"])
    if k in TEA_KINDS and q and q[1] in ("Stück", "Beutel"):
        a["grund"] = a["preis_cent"] / 100 / q[0]
        a["tee_beutel"] = True
        if packs and k in packs:
            cent, _, chain, brand, *_ = packs[k][0]
            if a["preis_cent"] * 25 > cent * q[0]:
                a["warnung"] = (
                    f"Eigenmarke pro Beutel laut Richtwert günstiger · {brand} bei {chain} ca. {euro(cent)} für 25 Beutel."
                )
        return
    if not q or not k or PRODUCTS[k][1] != q[1]:
        return
    a["grund"] = a["preis_cent"] / 100 / q[0]
    if packs and k in packs:
        for cent, _, chain, brand, *_ in packs[k]:
            if (k, chain, brand) in TEA_WEIGHTS:
                grams, _ = TEA_WEIGHTS[k, chain, brand]
                if round(a["grund"], 5) > round(cent * 10 / grams, 5):
                    a["warnung"] = (
                        f"Eigenmarke pro kg laut Richtwert günstiger · {brand} bei {chain} ca. {euro(cent)} für {grams:g} g."
                    )
                return
    if k in refs:
        p, c, b, *_ = refs[k]
        if round(a["grund"], 5) > p:
            if c == "*":
                a["warnung"] = (
                    f"Über dem geschätzten Einstiegspreis für {k} · ca. {euro(p * 100)}/{q[1]} (ohne Filialbezug)."
                )
                return
            label = "Reguläre Eigenmarke"
            a["warnung"] = (
                f"Achtung: {label} laut Richtwert günstiger · {b} {k} bei {c} für ca. {euro(p * 100)}/{q[1]}."
            )


def tipp(k, ref, start):
    p, c, b, dist, ziel, quelle, stand = ref
    if c == "*":
        st.caption(
            f"{k.replace('-', ' ')} · ca. {euro(p * 100)}/{PRODUCTS[k][1]} · {quelle} ohne Filialbezug · nicht in der Summe"
        )
        return
    strasse, plz, lat, lon = ziel
    zielpunkt = dict(lat=lat, lon=lon)
    st.success(f"{k} · {b} bei {c} · ca. {euro(p * 100)}/{PRODUCTS[k][1]}")
    st.caption(
        f"{strasse}, {plz} · {dist:.1f} km Luftlinie · {quelle} {stand or ''} · nicht in der Summe"
    )
    st.html(f"""<div class="wege"><a href="{route(start, zielpunkt, "transit")}" target="_blank" rel="noopener noreferrer">Mit Bus &amp; Bahn (VRS / ÖPNV)</a>
    <a href="{route(start, zielpunkt, "walking")}" target="_blank" rel="noopener noreferrer">Zu Fuß / Auto</a></div>""")


def umkreis(start):
    rows, status, pending = nearby(start)
    shops = []
    for dist, c, addr, y, x in rows:
        street, _, town = addr.partition(", ")
        code = re.search(r"\b\d{5}\b", town)
        shops.append((c, street, code[0] if code else town, y, x))
    st.session_state.filialen = shops
    with st.expander(f"{len(shops)} Filialen im Umkreis · {status}"):
        st.caption(
            "5 km Luftlinie · Fußweg grob geschätzt mit Faktor 1,3. Tatsächliche Route über den Button prüfen, besonders am Rhein."
        )
        if shops:
            f = st.selectbox("Kette", ["Alle"] + sorted({s[0] for s in shops}))
            subset = [s for s in shops if f == "Alle" or s[0] == f]

            def label(s):
                dist = haversine(start, s[3:])
                return f"{s[0]} · {s[1]}, {s[2]} · {dist:.2f} km"

            s = st.selectbox("Filialen nach Luftlinie", subset, format_func=label)
            st.write(label(s))
            st.caption(f"Zu Fuß ca. {1.3 * haversine(start, s[3:]):.1f} km")
            punkt = dict(lat=s[3], lon=s[4])
            st.html(f"""<div class="wege"><a href="{route(start, punkt, "transit")}" target="_blank" rel="noopener noreferrer">Mit Bus &amp; Bahn (VRS / ÖPNV)</a>
            <a href="{route(start, punkt, "walking")}" target="_blank" rel="noopener noreferrer">Zu Fuß / Auto</a></div>""")
        else:
            st.info("Keine Filialen im Umkreis gefunden.")
    if pending:
        filialfortschritt(start)


@st.fragment(run_every=2)
def filialfortschritt(start):
    _, _, jobs, _, _ = resources()
    cell = tuple(round(q, 2) for q in start)
    if cell not in jobs or jobs[cell][1].done():
        st.rerun()
    st.caption("Filialen werden im Hintergrund aktualisiert …")


def suche_ort(text, exakt):
    if not text:
        raise ValueError("Bitte Adresse, Veedel oder PLZ eingeben.")
    if norm(text) == norm(STANDARD):
        return PUNKT
    key = re.sub(r"^köln | köln$", "", norm(text))
    if key in PLZ:
        return PLZ[key]
    if key in PLACES:
        return PLACES[key]
    for name, position in PLACES.items():
        if normal(name) == normal(key):
            return position
    if not exakt:
        return standort(text, False)
    try:
        return standort(text, True)
    except ValueError:
        pass
    try:
        pos = locate(text)
        if pos:
            return pos
    except (requests.RequestException, ValueError, TypeError, KeyError):
        pass
    raise ValueError(
        "Kein eindeutiger Kölner Treffer oder Dienst offline. Bitte PLZ oder Veedel versuchen."
    )


WOCHE = "Wochenprospekt"
AKTION = "Preissensation unter der Woche"

# Je fünf Beispielangebote pro Filiale, Preise in Cent
DEMO = [
    [
        ("Butter", "250 g", 189),
        ("Nudeln", "500 g", 89),
        ("Mandarinen", "1 kg", 199),
        ("Weihnachtsgans", "4 kg", 3599),
        ("Bohrschrauber", "1 Stück", 3999),
    ],
    [
        ("Vollmilch", "1 l", 99),
        ("Mehl", "1 kg", 69),
        ("Äpfel", "1 kg", 179),
        ("Ente", "2 kg", 1199),
        ("Lebkuchen", "300 g", 229),
    ],
    [
        ("Butter", "250 g", 179),
        ("Zucker", "1 kg", 99),
        ("Tomaten", "500 g", 149),
        ("Rotkohl", "680 g", 139),
        ("Christstollen", "500 g", 349),
    ],
    [
        ("Bananen", "1 kg", 129),
        ("Kartoffeln", "2,5 kg", 249),
        ("Rapsöl", "1 l", 179),
        ("Klöße", "750 g", 189),
        ("Vollmilch", "1 l", 109),
    ],
    [
        ("Eier", "10 Stück", 249),
        ("Orangen", "1 kg", 199),
        ("Kopfsalat", "1 Stück", 99),
        ("Raclette-Käse", "400 g", 399),
        ("Schweinebraten", "1 kg", 799),
    ],
    [
        ("Kaffee", "500 g", 549),
        ("Weihnachtsgans", "4 kg", 3399),
        ("Rotkohl", "680 g", 119),
        ("Christstollen", "500 g", 299),
        ("Eier", "10 Stück", 269),
    ],
]

SQL = """INSERT INTO angebote
(produkt,menge,preis_cent,markt,gueltig_von,gueltig_bis,art)
VALUES (?,?,?,?,?,?,?)"""


def setup(db, heute):
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS tee_lieferpreise(
            id TEXT PRIMARY KEY,cent INTEGER CHECK(cent>0),stand TEXT)""")
        db.executemany(
            "INSERT OR IGNORE INTO tee_lieferpreise VALUES(?,?,?)",
            [(key, t[-1], "2026-12-19") for key, t in TEA_ITEMS.items()],
        )
        db.execute("""CREATE TABLE IF NOT EXISTS getraenke_marken(
            produkt TEXT,marke TEXT,gebinde TEXT,cent INTEGER CHECK(cent>0),
            PRIMARY KEY(produkt,marke,gebinde))""")
        db.execute("""UPDATE OR IGNORE getraenke_marken SET produkt='Schwarztee'
                      WHERE produkt='Tee' AND marke='Meßmer Schwarztee' AND gebinde='50 g'""")
        db.executemany(
            "INSERT OR IGNORE INTO getraenke_marken(produkt,marke,gebinde,cent) VALUES(?,?,?,?)",
            PACKS,
        )
        db.execute(
            """CREATE TABLE IF NOT EXISTS koeln_referenz(produkt TEXT,kette TEXT,marke TEXT,einheit TEXT,preis REAL CHECK(preis>0),quelle TEXT DEFAULT 'Schätzwert',stand TEXT,PRIMARY KEY(produkt,kette))"""
        )
        db.execute(
            """CREATE TABLE IF NOT EXISTS koeln_filialen_cache(y REAL,x REAL,stand REAL,daten TEXT,PRIMARY KEY(y,x))"""
        )
        db.executemany(
            "INSERT OR IGNORE INTO koeln_referenz(produkt,kette,marke,einheit,preis) VALUES(?,?,?,?,?)",
            SEED,
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS radar_meta (name TEXT PRIMARY KEY, wert TEXT)"
        )
        db.execute("""CREATE TABLE IF NOT EXISTS filialen (
            markt TEXT PRIMARY KEY, strasse TEXT, plz TEXT, lat REAL, lon REAL)""")
        db.executemany("INSERT OR IGNORE INTO filialen VALUES (?,?,?,?,?)", STAMM)
        db.execute(
            """UPDATE filialen SET strasse=?, plz=?, lat=?, lon=?
                      WHERE markt='EDEKA' AND strasse IN ('Berrenrather Straße 339',
                      'Dürener Straße 199–203','Dürener Straße 199-203')""",
            ZICK[1:],
        )
        db.execute("""CREATE TABLE IF NOT EXISTS angebote (
            id INTEGER PRIMARY KEY, produkt TEXT, menge TEXT, preis_cent INTEGER,
            markt TEXT, gueltig_von TEXT, gueltig_bis TEXT, art TEXT)""")
        if "art" not in [r[1] for r in db.execute("PRAGMA table_info(angebote)")]:
            db.execute("ALTER TABLE angebote ADD COLUMN art TEXT DEFAULT 'Bestand'")
        for feld in ("kategorie", "quelle", "webid", "filiale", "preisfiliale"):
            if feld not in [r[1] for r in db.execute("PRAGMA table_info(angebote)")]:
                db.execute(f"ALTER TABLE angebote ADD COLUMN {feld} TEXT")
        # Nur automatisch importierte Filialadressen als Preisquelle übernehmen.
        # Vor-Ort-Einträge und explizite Adressen ohne Webquelle bleiben fest.
        db.execute("""UPDATE angebote SET preisfiliale=filiale, filiale=NULL
                      WHERE filiale IS NOT NULL AND preisfiliale IS NULL
                      AND art <> 'Vor Ort' AND quelle LIKE 'https://%' AND webid IS NOT NULL""")
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS webangebot ON angebote(webid)")
        if not db.execute(
            "SELECT 1 FROM angebote WHERE art='Beispiel' LIMIT 1"
        ).fetchone():
            ende = (heute + timedelta(days=13)).isoformat()
            db.executemany(
                SQL,
                [
                    (name, menge, cent, f[0], heute.isoformat(), ende, "Beispiel")
                    for f, gruppe in zip(STAMM, DEMO)
                    for name, menge, cent in gruppe
                ],
            )


def standort(text, genau):
    codes = re.findall(r"\b\d{5}\b", text)
    if len(codes) > 1 or (codes and codes[0] not in PLZ):
        raise ValueError("Bitte gib eine gültige Kölner PLZ ein.")
    plz = codes[0] if codes else None
    if not genau:
        if not plz:
            raise ValueError(
                "Bitte ergänze eine PLZ oder aktiviere die genaue Adresssuche."
            )
        return PLZ[plz]

    rest = re.sub(r"\b(?:\d{5}|Köln|Koeln)\b", "", text, flags=re.I).strip(" ,")
    m = re.fullmatch(r"([a-zA-ZäöüÄÖÜß .-]+?)\s*(\d{1,4}[a-zA-Z]?)", rest)
    if not m:
        raise ValueError(
            "Bitte gib Straße und Hausnummer ein, etwa Dürener Straße 246."
        )
    strasse = re.sub(r"str(?:asse|aße|\.)?$", "Str.", m[1].strip(), flags=re.I)
    where = f"UPPER(strasse)='{strasse.upper()}' AND hausnr='{m[2].lower()}'"
    if plz:
        where += f" AND postleitzahlgebiet='{plz}'"
    url = (
        "https://geoportal.stadt-koeln.de/arcgis/rest/services/"
        "basiskarten/adressen_gesamt/MapServer/0/query?"
    )
    params = urlencode(
        dict(where=where, outFields="postleitzahlgebiet", outSR=4326, f="json")
    )
    try:
        with urlopen(url + params, timeout=12) as antwort:
            treffer = json.load(antwort)["features"]
        if len(treffer) == 1:
            punkt = treffer[0]["geometry"]
            return punkt["y"], punkt["x"]
    except (OSError, KeyError, ValueError, TypeError):
        raise ValueError("Geoportal nicht erreichbar. Nutze die Offline-Suche mit PLZ.")
    raise ValueError(
        "Adresse nicht eindeutig gefunden. Prüfe Straße, Hausnummer und PLZ."
    )


def haversine(start, ziel):
    a, b = map(math.radians, start)
    c, d = map(math.radians, ziel)
    h = (
        math.sin((c - a) / 2) ** 2
        + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    )
    return 12742.0176 * math.asin(math.sqrt(min(1, h)))


def route(start, markt, modus):
    daten = {
        "api": 1,
        "origin": f"{start[0]},{start[1]}",
        "destination": f"{markt['lat']},{markt['lon']}",
        "travelmode": modus,
    }
    if modus != "transit":
        daten["dir_action"] = "navigate"
    return escape("https://www.google.com/maps/dir/?" + urlencode(daten))


WARE = re.compile(
    r"\b(?:"
    + "|".join(
        re.escape(alias).replace(r"\ ", r"[\s–—-]+")
        for k in sorted(TEA_RANGE)
        for alias in DRINK_ALIASES[k]
    )
    + "|"
    + "|".join(re.escape(a) for _, _, aliases in PRODUCTS.values() for a in aliases)
    + "|"
    + "|".join(
        re.escape(a)
        for a in sorted(set(BRANDS) | KOELSCH_TERMS | {name for _, name, _, _ in PACKS})
    )
    + r"|Bohrschrauber|Milka|Raclette|Gänsekeulen|Bio-Butter|Süßrahmbutter|Weizenbrötchen|Fleisch|Wurst|Fisch|Saft|Öl|Brot|Gänsebrust)\b",
    re.I,
)
MENGE = re.compile(
    r"(?<!\w)(?:\d+\s*[x×]\s*)?\d+(?:[.,]\d+)?\s*-?\s*"
    r"(?:kg|g|ml|cl|l|liter|stück|stk|teebeutel|filterbeutel|beutel|er|packung|bund|kopf|glas|dose|flasche|netz)\b",
    re.I,
)
PREIS = re.compile(
    r"(?<![\d.,])(?:€\s*)?(\d{1,3})[.,]\s*(\d{2})(?!\d|\s*(?:kg|g|l|ml)\b)(?:\s*(?:€|EUR))?",
    re.I,
)


def spalten(text):
    # Parallele Produktspalten anhand großer Lücken in der Titelzeile trennen.
    grenzen = [0]
    gruppe = []
    for z in text.splitlines():
        namen = [
            m.start() for m in re.finditer(r"(?<!\S)\S", z) if WARE.match(z, m.start())
        ]
        if namen:
            for links, rechts in zip(grenzen, grenzen[1:] + [None]):
                yield from (r[links:rechts] for r in gruppe)
                yield None
            grenzen = [0] + [i for i in namen[1:] if z[:i].endswith("     ")]
            gruppe = []
        gruppe.append(z)
    for links, rechts in zip(grenzen, grenzen[1:] + [None]):
        yield from (r[links:rechts] for r in gruppe)
        yield None


def lesen(daten):
    zeilen = []
    for seite in PdfReader(io.BytesIO(daten)).pages:
        text = (
            seite.extract_text(extraction_mode="layout") or seite.extract_text() or ""
        )
        block = ""
        for zeile in spalten(text):
            if zeile is None:
                block = ""
                continue
            z = " ".join(zeile.replace("\u00ad", "").split())
            if not z:
                continue
            z = re.sub(r"\d{1,2}\.\d{1,2}\.\d{2,4}", "", z)
            z = re.sub(r"(?:statt|UVP|=)\s*€?\s*\d+[.,]\d\d\s*€?", "", z, flags=re.I)
            block = (block + " " + z).strip()
            while p := PREIS.search(block):
                links, block = block[: p.start()], block[p.end() :]
                if not WARE.search(links):
                    continue
                m = MENGE.search(links)
                menge = m[0] if m else ""
                name = MENGE.sub("", links).strip(" -*:;€|")
                preis = f"{p[1]},{p[2]}"
                zeilen.append(f"{name.replace(';', ' ')}; {menge}; {preis}")
            block = block[-180:] if WARE.search(block) else ""
    return "\n".join(dict.fromkeys(zeilen))


def speichern(db, text, markt, art, von, bis):
    if bis < von:
        raise ValueError("Das Enddatum liegt vor dem Startdatum.")
    rows = []
    for i, z in enumerate(text.splitlines(), 1):
        if not z.strip():
            continue
        teile = [t.strip() for t in z.split(";")]
        if len(teile) != 3 or not all(teile):
            raise ValueError(f"Zeile {i} bitte als Produkt; Menge; Preis eingeben.")
        name, menge, preis = teile
        p = re.fullmatch(r"(\d{1,4})[.,](\d{2})\s*€?", preis)
        if not p or int(p[1] + p[2]) == 0:
            raise ValueError(f"Preis in Zeile {i} prüfen, etwa 1,79.")
        rows.append(
            (
                name,
                menge,
                int(p[1] + p[2]),
                markt,
                von.isoformat(),
                bis.isoformat(),
                art,
            )
        )
    if not rows:
        raise ValueError("Mindestens ein Angebot eintragen.")
    with db:
        db.execute("BEGIN IMMEDIATE")
        for r in rows:
            if not db.execute(
                """SELECT 1 FROM angebote WHERE produkt=? AND menge=?
                AND preis_cent=? AND markt=? AND gueltig_von=? AND gueltig_bis=?
                AND art=?""",
                r,
            ).fetchone():
                db.execute(SQL, r)


FEEDS = {
    "Penny": (None, "penny", "DE-1050"),
    "Lidl": ("Lidl/p-r74", "lidl", "DE-1013"),
    "ALDI SÜD": ("ALDI-SUeD/p-r90", "aldisued-de", "DE-77"),
    "REWE": ("REWE/p-r101", "rewe-de", "DE-1062"),
    "Netto": ("Netto-Marken-Discount/p-r9", "netto-marken-discount-de", "DE-1034"),
    "EDEKA": ("EDEKA/p-r107", "edeka", "DE-220164"),
    "Kaufland": ("Kaufland/p-r2801", "kaufland", "DE-424316869"),
}
BERLIN = ZoneInfo("Europe/Berlin")


def tag(s):
    return datetime.fromisoformat(s).astimezone(BERLIN).date()


def seite(url):
    html = laden(url)
    script = re.search(
        r'<script[^>]+id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S
    )
    return json.loads(script[1])["props"]["pageProps"]["pageInformation"]


def abruf(markt, heute, filialurl=None, info_lokal=None, ids=None, f=None):
    pfad, ersatz, kennung = FEEDS[markt]
    urls = ["https://www.meinprospekt.de/koeln/" + ersatz]
    if pfad:
        urls.insert(0, "https://www.kaufda.de/Koeln/" + pfad)
    if filialurl:
        urls = [filialurl] + urls
    ergebnis = {}
    for url in urls:
        try:
            info = info_lokal if url == filialurl else seite(url)
            if info["city"]["name"] != "Köln":
                continue
            rows = []
            for o in info["offers"]["main"]["items"]:
                try:
                    if (
                        f
                        and url != filialurl
                        and o.get("parentContent", {}).get("id") not in ids
                    ):
                        continue
                    if o["publisherId"] != kennung:
                        continue
                    von, bis = tag(o["validFrom"]), tag(o["validUntil"])
                    p = o["prices"]
                    cent = round(100 * float(p["mainPrice"]))
                    if not (
                        von <= heute <= bis and cent > 0 and p["currencyCode"] == "EUR"
                    ):
                        continue
                    bed = " ".join(
                        str(c.get("other") or "") for c in p.get("conditions", [])
                    )
                    if p.get("priceRange") or re.search(
                        r"plus|coupon|card|app|bonus|karte|online", bed, re.I
                    ):
                        continue
                    name = " ".join(filter(None, [o.get("brand"), o["title"]])).strip()
                    text = (o.get("description") or "") + " " + bed
                    m = MENGE.search(name) or MENGE.search(text)
                    menge = (
                        m[0]
                        if m
                        else ("1 Stück" if "stück" in bed.lower() else "k. A.")
                    )
                    kat = (o.get("categories") or ["Sonstiges"])[0]
                    art = "Kurzaktion" if (bis - von).days <= 2 else WOCHE
                    rows.append(
                        (
                            name,
                            menge,
                            cent,
                            markt,
                            von.isoformat(),
                            bis.isoformat(),
                            art,
                            kat,
                            filialurl or url,
                            (filialurl or kennung) + ":" + o["id"],
                            json.dumps(f[1:]) if f else None,
                        )
                    )
                except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
                    continue
            for r in rows:
                ergebnis[r[9]] = r
            if rows and not f:
                break
        except Exception:
            continue
    return list(ergebnis.values())


# Dürener Straße. Die Nummern verweisen auf die jeweiligen Filialseiten.
R246 = FILIALEN[2]
MP = {"270650": ZICK, "128129": R132, "128143": R246}
REWE = {"1940034": R246, "1940362": R132}
EDEKA = {"070992": ZICK, "070696": ROMANO}


def laden(url):
    with urlopen(url, timeout=10) as r:
        return r.read(6000000).decode()


def klar(html):
    return " ".join(unescape(re.sub("<[^>]+>", " ", html)).split())


def filialpreis(f, url, name, beschreibung, preis, von, bis, kategorie):
    menge = MENGE.search(name or "") or MENGE.search(beschreibung.split("=")[0])
    cent = round(100 * float(preis.replace(",", ".")))
    if not name or not 0 < cent <= 999999:
        raise ValueError("Preis prüfen.")
    return (
        name,
        menge[0] if menge else "k. A.",
        cent,
        f[0],
        von.isoformat(),
        bis.isoformat(),
        "Kurzaktion" if (bis - von).days <= 2 else WOCHE,
        kategorie,
        url,
        None,
        json.dumps(f[1:]),
    )


def rewe(nr, heute):
    f = REWE[nr]
    haus = f[1].split()[-1].replace("–", "-")
    url = (
        f"https://www.rewe.de/angebote/koeln-lindenthal/{nr}/rewe-duerener-str-{haus}/"
    )
    html = laden(url)
    von = heute - timedelta(days=heute.weekday())
    bis = von + timedelta(days=6)
    if f"{von:%d.%m.} bis {bis:%d.%m.}" not in html:
        return []
    rows = []
    for block in html.split('data-categories-target="offer"')[1:]:
        block = block.split("</article>")[0]
        attrs = dict(re.findall(r'data-([\w-]+)="([^"]*)"', block))
        if (
            attrs.get("offer-wwident") != nr
            or attrs.get("offer-week") != von.strftime("%G/%V")
            or "bonus" in attrs.get("category", "")
        ):
            continue
        name = attrs.get("offer-title")
        if not name:
            continue
        p = re.search(
            r'aria-label="' + re.escape(name) + r", (?:Aktionspreis )?(\d+,\d\d) €",
            block,
        )
        if p:
            details = re.findall(r'__additional">([^<]*)', block)
            text = " ".join(t for t in details if "=" not in t)
            rows.append(
                filialpreis(
                    f,
                    url,
                    unescape(name),
                    klar(text),
                    p[1],
                    von,
                    bis,
                    attrs.get("category", "Angebot").replace("-", " ").capitalize(),
                )
            )
    return rows


def edeka(nr, heute):
    f = EDEKA[nr]
    url = f"https://www.edeka.de/maerkte/{nr}/angebote/"
    html = laden(url)
    text = klar(html)
    zeit = re.search(
        r"Gültig vom (\d{2}\.\d{2}\.\d{4}) bis zum (\d{2}\.\d{2}\.\d{4})", text
    )
    if not zeit or f[2] + " Köln" not in text or f[1].split("–")[0] not in text:
        return []
    von, bis = [datetime.strptime(s, "%d.%m.%Y").date() for s in zeit.groups()]
    if not von <= heute <= bis:
        return []
    rows = []
    for dialog in re.findall(r"<dialog\b.*?</dialog>", html, re.S):
        t = klar(dialog)
        name = re.search(r"Angebot: (.+?) \d+[.,]\d\d ", t)
        p = re.search(r"(?:Festpreis|Rabattierter Preis) von (\d+[.,]\d\d)\s*€", t)
        if name and p:
            details = re.split("Grundpreis|Niedrigster|Artikel sind", t[p.end() :])[0]
            rows.append(
                filialpreis(f, url, name[1], details, p[1], von, bis, "Filialangebot")
            )
    return rows


def meinprospekt(nr, heute):
    f = MP[nr]
    url = "https://www.meinprospekt.de/koeln/filialen/" + FEEDS[f[0]][1] + "/" + nr
    info = seite(url)
    store = info["store"]
    if (
        str(store["publicId"]) != nr
        or str(store["zipCode"]) != "50931"
        or "Dürener" not in store["street"]
    ):
        return []
    ids = {
        x["contentId"]
        for x in info["brochures"]["viewer"]
        if x["publisher"]["id"] == FEEDS[f[0]][2]
        and tag(x["validFrom"]) <= heute <= tag(x["validUntil"])
    }
    return abruf(f[0], heute, url, info, ids, f)


def marktguru(markt, heute):
    url = "https://www.marktguru.de/rl/" + markt.lower() + "/koeln"
    html = laden(url)
    rows = []
    for link, inhalt in re.findall(r'href="(/stores/\d+)"[^>]*>(.*?)</a>', html, re.S):
        adresse = klar(inhalt)
        if "50931" not in adresse or "Dürener" not in adresse:
            continue
        f = next(
            (f for f in MP.values() if f[0] == markt and f[1].split("–")[0] in adresse),
            None,
        )
        if not f:
            continue
        ziel = "https://www.marktguru.de" + link
        seite_html = laden(ziel)
        for script in re.findall(
            r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>',
            seite_html,
            re.S,
        ):
            try:
                obj = json.loads(script)
            except ValueError:
                continue
            stapel = [obj]
            while stapel:
                item = stapel.pop()
                if isinstance(item, list):
                    stapel.extend(item)
                if not isinstance(item, dict):
                    continue
                stapel.extend(item.values())
                if item.get("@type") != "Product":
                    continue
                angebote = item.get("offers", [])
                for o in angebote if isinstance(angebote, list) else [angebote]:
                    try:
                        ort = o["availableAtOrFrom"]["address"]
                        if (
                            str(ort["postalCode"]) != "50931"
                            or f[1].split("–")[0] not in ort["streetAddress"]
                            or o["priceCurrency"] != "EUR"
                        ):
                            continue
                        von = date.fromisoformat(
                            o.get("validFrom", heute.isoformat())[:10]
                        )
                        bis = date.fromisoformat(
                            (o.get("priceValidUntil") or o["validThrough"])[:10]
                        )
                        if von <= heute <= bis:
                            rows.append(
                                filialpreis(
                                    f,
                                    ziel,
                                    item["name"],
                                    item["name"]
                                    + " "
                                    + str(item.get("description", "")),
                                    str(o["price"]),
                                    von,
                                    bis,
                                    "Filialangebot",
                                )
                            )
                    except (KeyError, TypeError, ValueError, OverflowError):
                        continue
    return rows


def eintragen(db, rows):
    with db:
        for r in rows:
            if not r[9]:
                ident = json.dumps(
                    [r[0].casefold(), r[1].casefold(), r[3], r[5], r[8], r[10]]
                )
                r = (*r[:9], hashlib.sha256(ident.encode()).hexdigest(), r[10])
            r = (*r[:10], None, r[10]) if r[8] and r[6] != "Vor Ort" else (*r, None)
            db.execute(
                """INSERT INTO angebote
                (produkt,menge,preis_cent,markt,gueltig_von,gueltig_bis,art,kategorie,quelle,webid,filiale,preisfiliale)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(webid) DO UPDATE SET
                produkt=excluded.produkt, menge=excluded.menge, preis_cent=excluded.preis_cent,
                gueltig_von=excluded.gueltig_von, gueltig_bis=excluded.gueltig_bis,
                art=excluded.art, kategorie=excluded.kategorie, quelle=excluded.quelle,
                filiale=excluded.filiale, preisfiliale=excluded.preisfiliale WHERE excluded.preis_cent <= angebote.preis_cent
                OR angebote.gueltig_bis < excluded.gueltig_von OR excluded.art='Vor Ort'""",
                r,
            )


def aktualisieren(db, heute):
    status = []
    with ThreadPoolExecutor(max_workers=5) as pool:
        jobs = {m + " · Köln": pool.submit(abruf, m, heute) for m in FEEDS}
        for quelle, fun, stores in [
            ("REWE", rewe, REWE),
            ("EDEKA", edeka, EDEKA),
            ("MeinProspekt", meinprospekt, MP),
        ]:
            for nr, f in stores.items():
                jobs[quelle + " · " + f[1]] = pool.submit(fun, nr, heute)
        for m in ("REWE", "EDEKA"):
            jobs["Marktguru · " + m + " 50931"] = pool.submit(marktguru, m, heute)
        tea_jobs = [pool.submit(update_tea, path) for path in TEA_PAGES]
        for titel, job in jobs.items():
            try:
                rows = job.result()
                if rows:
                    eintragen(db, rows)
                    status.append(f"{titel} · {len(rows)} Angebote geprüft")
                else:
                    status.append(
                        titel
                        + " · Keine eindeutig zugeordneten aktuellen Preise verfügbar."
                    )
            except Exception:
                status.append(
                    titel
                    + " · Abruf oder Speicherung fehlgeschlagen. Bitte später erneut versuchen."
                )
        for job in tea_jobs:
            try:
                fresh = job.result()
                with db:
                    db.executemany(
                        "INSERT OR REPLACE INTO tee_lieferpreise VALUES(?,?,?)",
                        [(key, price, heute.isoformat()) for key, price in fresh],
                    )
            except (
                requests.RequestException,
                ValueError,
                TypeError,
                KeyError,
                AttributeError,
                IndexError,
                sqlite3.Error,
            ):
                continue  # Letzten Abruf mit ursprünglichem Datum behalten.
    return status


def adresse(markt, ort):
    if not ort:
        standard = next(
            (f for f in st.session_state.get("filialen", FILIALEN) if f[0] == markt),
            None,
        )
        if not standard:
            raise ValueError(
                "Keine Filiale dieser Kette in der Nähe. Bitte Adresse ergänzen."
            )
        return standard[1:]
    strasse = re.sub(r"\b(?:\d{5}|Köln|Koeln)\b", "", ort, flags=re.I).strip(" ,")
    code = re.search(r"\b\d{5}\b", ort)
    for f in st.session_state.get("filialen", []) + FILIALEN:
        if (
            markt == f[0]
            and strasse.casefold().replace("-", "–")
            == f[1].casefold().replace("-", "–")
            and (not code or code[0] == f[2])
        ):
            return f[1:]
    if not re.search(r"\d", strasse):
        if not strasse or not code:
            raise ValueError("Bitte Straße und PLZ ergänzen oder das Feld leer lassen.")
        return (strasse + " (ungefähr)", code[0], *standort(ort, False))
    return (strasse, code[0] if code else "", *standort(ort, True))


def schnell(db, heute):
    with st.form("vorort"):
        st.subheader("Lokalen Markt-Preis eintragen")
        markt = st.selectbox(
            "Markt", ["EDEKA", "REWE", "ALDI SÜD", "LIDL", "Netto", "Kaufland", "Penny"]
        )
        ort = st.text_input(
            "Filiale / Straße", placeholder="Leer = nächste Filiale"
        ).strip()
        st.caption(
            "Leer lassen für die nächste Filiale der gewählten Kette oder Marktadresse angeben. Einträge sind für alle Tester sichtbar."
        )
        artikel = st.text_input(
            "Artikel & Menge", placeholder="Deutsche Markenbutter 250 g"
        ).strip()
        preis = st.number_input("Preis in €", 0.01, 9999.99, 0.88, 0.01, format="%.2f")
        bis = st.date_input(
            "Gültig bis",
            heute + timedelta(days=(5 - heute.weekday()) % 7),
            min_value=heute,
            format="DD.MM.YYYY",
            key="vorort_bis",
        )
        if not st.form_submit_button(
            "Preis sofort speichern", type="primary", width="stretch"
        ):
            return
    try:
        if markt == "LIDL":
            markt = "Lidl"
        m = MENGE.search(artikel)
        name = MENGE.sub("", artikel, count=1).strip(" ,-")
        if (
            not name
            or not re.search(r"[a-zäöüß]", name, re.I)
            or not bis
            or bis < heute
        ):
            raise ValueError("Bitte Artikel und Gültigkeit prüfen.")
        f = adresse(markt, ort)
        eintragen(
            db,
            [
                (
                    name,
                    m[0] if m else "k. A.",
                    round(preis * 100),
                    markt,
                    heute.isoformat(),
                    bis.isoformat(),
                    "Vor Ort",
                    "Ladenpreis",
                    None,
                    None,
                    json.dumps(f),
                )
            ],
        )
        st.session_state.preise = "Web und PDF"
        st.success(
            f"{markt} · {f[0]} · {artikel} für {euro(round(preis * 100))} gespeichert."
        )
    except (ValueError, sqlite3.Error) as e:
        st.warning(str(e))


def upload(db, heute):
    with st.expander("Prospekte & Preissensationen"):
        st.button(
            "Aktuelle Kölner Wochenprospekte automatisch abrufen",
            type="primary",
            width="stretch",
            on_click=manuell_starten,
        )
        for meldung in st.session_state.get("status", []):
            st.write(meldung)
        st.caption(
            "Regionale Auswahl von kaufDA oder MeinProspekt. Filialpreise können abweichen. "
            "Webangebote bis drei Tage werden als Kurzaktion markiert."
        )
        st.markdown(
            "[EDEKA Zickuhr · Originalprospekt](https://www.edeka.de/maerkte/070992/prospekte/)"
        )
        schnell(db, heute)
        st.subheader("PDF manuell hochladen")
        markt = st.selectbox("Supermarkt", [f[0] for f in STAMM] + ["Penny"])
        art = st.radio("Angebotsart", [WOCHE, AKTION])
        montag = heute + timedelta(
            days=1 if heute.weekday() == 6 and art == WOCHE else 0
        )
        von = st.date_input("Gültig ab", montag, format="DD.MM.YYYY", key="ab" + art)
        bis = st.date_input(
            "Gültig bis",
            montag + timedelta(days=6 - montag.weekday()),
            format="DD.MM.YYYY",
            key="bis" + art,
        )
        pdf = st.file_uploader("Prospekt als PDF", type="pdf")
        if pdf is None:
            return
        daten = pdf.getvalue()
        key = hashlib.sha256(daten).hexdigest()
        if st.session_state.get("pdf") != key or "entwurf" not in st.session_state:
            try:
                with st.spinner("Prospekt wird lokal gelesen …"):
                    vorschlag = lesen(daten)
            except Exception:
                st.error("PDF nicht lesbar. Bitte prüfe Datei und Passwortschutz.")
                return
            st.session_state.pdf = key
            st.session_state.entwurf = vorschlag
        st.caption(
            "Bitte mit dem PDF abgleichen. Fehlende Zeilen ergänzen, falsche löschen. "
            "Bei Scans ohne Text bitte manuell eintragen."
        )
        text = st.text_area(
            "Produkt; Menge; Preis in Euro",
            key="entwurf",
            placeholder="Butter; 250 g; 1,79",
            height=190,
        )
        if st.button("Geprüfte Angebote speichern"):
            try:
                speichern(db, text, markt, art, von, bis)
                st.success("Gespeichert. Nur im gewählten Zeitraum sichtbar.")
            except ValueError as e:
                st.warning(str(e))


def euro(cent):
    return f"{cent / 100:.2f} €".replace(".", ",")


@st.cache_data(ttl=30, show_spinner=False)
def heimnetz():
    ips = []
    if sys.platform == "win32":
        befehl = (
            "Get-NetAdapter -Physical | Where-Object Status -eq 'Up' | "
            "Sort-Object { $_.ifType -ne 71 } | ForEach-Object { "
            "Get-NetIPAddress -InterfaceIndex $_.ifIndex -AddressFamily IPv4 "
            "-AddressState Preferred -ErrorAction SilentlyContinue | "
            "Select-Object -ExpandProperty IPAddress }"
        )
        try:
            ips = (
                subprocess.check_output(
                    [
                        "powershell.exe",
                        "-NoProfile",
                        "-NonInteractive",
                        "-Command",
                        befehl,
                    ],
                    timeout=6,
                    stderr=subprocess.DEVNULL,
                    creationflags=0x08000000,
                )
                .decode("ascii", "ignore")
                .split()
            )
        except (OSError, subprocess.SubprocessError):
            pass
    if not ips:
        try:
            ips = socket.gethostbyname_ex(socket.gethostname())[2]
        except OSError:
            return []
    return list(
        dict.fromkeys(
            ip
            for ip in ips
            if re.match(r"^(?:10\.|192\.168\.|172\.(?:1[6-9]|2\d|3[01])\.)", ip)
        )
    )


def smartphone():
    with st.expander("Auf dem Smartphone öffnen"):
        ips = heimnetz()
        if not ips:
            st.warning("Keine Heimnetz-IP erkannt. Prüfe die WLAN-Verbindung am PC.")
            return
        ip = ips[0] if len(ips) == 1 else st.selectbox("Netzwerkadresse", ips)
        link = f"http://{ip}:{st.get_option('server.port')}"
        st.markdown(f"### [{link}]({link})")
        st.code(link, language=None, wrap_lines=True)
        st.write(
            "Solange dein PC läuft und dein Handy im selben WLAN ist, "
            "öffne diese Adresse im Handy-Browser."
        )


def export(korb, fehlend, gesamt, rest, hints=None):
    if st.button("Einkaufszettel für unterwegs kopieren / teilen", width="stretch"):
        st.session_state.zeigen = not st.session_state.get("zeigen", False)
    if not st.session_state.get("zeigen", False):
        return
    zeilen = ["PREISRADAR · KÖLN"]
    markt = None
    for a, km, key in sorted(
        korb, key=lambda x: (x[0]["markt"], x[0]["strasse"], x[0]["produkt"])
    ):
        if markt != (a["markt"], a["strasse"], a["plz"]):
            markt = (a["markt"], a["strasse"], a["plz"])
            zeilen += ["", a["markt"], f"{a['strasse']}, {a['plz']} Köln"]
        haken = "☑" if st.session_state.get(key, False) else "☐"
        bis = date.fromisoformat(a["gueltig_bis"])
        info = f" ({a['art']})" if a["art"] in ("Bestand", "Beispiel") else ""
        if a["hinweis"]:
            info += " · " + a["hinweis"]
        zeilen.append(
            f"{haken} {a['produkt']} · {a['menge']} · {euro(a['preis_cent'])} "
            f"· bis {bis:%d.%m.%Y}{info}"
        )
    if hints:
        zeilen += ["", "Richtwerte ohne Pfand · keine Angebote · nicht in der Summe"]
        for query, prices in hints.items():
            zeilen.append(
                query + " (Kategorievergleich)"
                if all(not p[1] or p[1] in KOELSCH_GENERIC for p in prices)
                else query
            )
            zeilen.extend(price_lines(prices))
    if fehlend:
        zeilen += ["", "Ohne Angebot: " + ", ".join(fehlend)]
    zeilen += ["", f"Gesamt {euro(gesamt)} · Offen {euro(rest)}"]
    text = "\n".join(zeilen)
    st.caption(
        "Text markieren und in WhatsApp oder Notizen einfügen. "
        "Alternativ als Textdatei auf dem Handy speichern."
    )
    st.code(text, language=None, wrap_lines=True)
    st.download_button(
        "Einkaufszettel als TXT speichern",
        text.encode("utf-8-sig"),
        file_name="Einkaufszettel.txt",
        mime="text/plain",
        on_click="ignore",
    )


def reset():
    for k in list(st.session_state):
        if k.startswith("korb_"):
            st.session_state[k] = False


def karte(a, km, start, key):
    dist = f"{km:.1f}".replace(".", ",")
    bis = date.fromisoformat(a["gueltig_bis"])
    art = escape(a["art"])
    if a["art"] == AKTION:
        art = "<mark>⚡ Preissensation</mark>"
    if a["art"] == "Kurzaktion":
        art = "<mark>⚡ Kurzaktion</mark>"
    quelle = ""
    if a["quelle"]:
        label = "Preisquelle" if a["preisfiliale"] else "Köln-Angebote"
        quelle = f' · <a href="{escape(a["quelle"])}" target="_blank" rel="noopener noreferrer">{label}</a>'
    with st.container(border=True):
        fertig = st.session_state.get(key, False)
        st.html(f"""
        <section class="{"fertig" if fertig else "offen"}">
          <strong>{euro(a["preis_cent"])}</strong><b>{escape(a["produkt"])}</b> · {escape(a["menge"])}
          <div>{escape(a["markt"])} · {dist} km Luftlinie · bis {bis:%d.%m.%Y}</div>
          <small>{escape(a["strasse"])}, {escape(a["plz"])} Köln</small>
          <div>{art} {escape(a["kategorie"] or "")}{quelle}</div>
          <small>{escape(a["hinweis"])}</small>
        </section>""")
        if a.get("tee_beutel"):
            st.caption(
                f"{a['grund'] * 100:.2f} ct/Beutel".replace(".", ",") + " · Getränke"
            )
        elif a.get("grund") is not None:
            st.caption(
                f"{euro(a['grund'] * 100)}/{PRODUCTS[a['gruppe']][1]} · {PRODUCTS[a['gruppe']][0]}"
            )
        elif a.get("gruppe"):
            st.caption("Kein verlässlicher Grundpreis aus der Mengenangabe ableitbar.")
        if a.get("warnung"):
            st.warning(a["warnung"])
        st.checkbox("Im Einkaufswagen / erledigt", key=key)
        st.html(f"""<div class="wege">
          <a href="{route(start, a, "transit")}" target="_blank" rel="noopener noreferrer">
            Mit Bus &amp; Bahn (VRS / ÖPNV)</a>
          <a href="{route(start, a, "walking")}" target="_blank" rel="noopener noreferrer">
            Zu Fuß / Auto</a></div>""")


def naechste(start):
    auswahl = {}
    for markt, strasse, plz, lat, lon in st.session_state.get("filialen", FILIALEN):
        km = haversine(start, (lat, lon))
        if markt not in auswahl or km < auswahl[markt][0]:
            auswahl[markt] = (km, (strasse, plz, lat, lon))
    return auswahl


def zuordnen(row, start, auswahl):
    a = dict(row)
    a["hinweis"] = ""
    if a["filiale"]:
        ziel = json.loads(a["filiale"])
        km = haversine(start, ziel[2:])
    else:
        km, ziel = auswahl[a["markt"]]
        if a["preisfiliale"]:
            original = json.loads(a["preisfiliale"])
            if original[:2] != list(ziel[:2]):
                a["hinweis"] = (
                    f"Preis aus {original[0]}, {original[1]}. "
                    "In der nächsten Filiale nicht bestätigt."
                )
        elif a["art"] not in ("Beispiel", "Bestand"):
            a["hinweis"] = "Preis für diese Filiale nicht bestätigt."
    a["strasse"], a["plz"], a["lat"], a["lon"] = ziel
    return a, km


SYNONYME = {
    "vollmilch": re.compile(
        r"\b(?:(?:frische[rn]?|h|haltbare|bio|land|frisch|voll)\s*)*milch\b"
        r"(?!\s*(?:schokolade|reis|pulver|schnitte|drink|kaffee)\b)"
    ),
    "weihnachtsgans": re.compile(
        r"\b(?:[a-z]*gans|[a-z]*gaense(?:braten|keulen?|brust|filet|schenkel)?)\b"
    ),
}


def passt(wort, a):
    name = a["produkt"]
    text = name + " " + a["menge"]
    key = normal(wort)
    if key in SYNONYME:
        produkt = normal(name)
        if key == "vollmilch" and re.search(
            r"\b(?:schokolade|schoko|butter|kakao|hafer|soja|mandel|fettarm\w*|magermilch)\b",
            produkt,
        ):
            return False
        return bool(SYNONYME[key].search(produkt))
    k = category(name)
    if k in DRINK_ALIASES:
        if re.search(r"\b(?:20|24)\s*[x×]", a["menge"], re.I):
            text += " Kasten Kiste"
        elif k == "Kölsch":
            if has(drinkkey(text), "flasche"):
                text += " Einzelflasche"
            if has(drinkkey(text), "dose"):
                text += " Einzeldose"
    return matches(wort, text, k)


def einkauf(db, heute, start, liste, filterwahl):
    auswahl = naechste(start)
    rows = db.execute(
        """SELECT * FROM angebote
        WHERE ? BETWEEN gueltig_von AND gueltig_bis""",
        (heute.isoformat(),),
    )
    refs = referenzen(db, auswahl)
    packs = tea_packs(db, auswahl)
    teas = set()

    lokal = []
    for a in rows:
        if filterwahl == "Nur PDF" and (a["webid"] or a["art"] not in (WOCHE, AKTION)):
            continue
        if filterwahl == "Web und PDF" and a["art"] in ("Bestand", "Beispiel"):
            continue
        if (
            a["preisfiliale"]
            and not a["filiale"]
            and category(a["produkt"]) in TEA_RANGE
        ):
            a = dict(a)
            a["filiale"] = a["preisfiliale"]
        if not a["filiale"] and a["markt"] not in auswahl:
            continue
        a, km = zuordnen(a, start, auswahl)
        if km <= RADIUS:
            vergleich(a, refs, packs)
            lokal.append((a, km))

    korb, fehlend, summen = [], [], {}
    gesamt = rest = sparen = vergleichbar = 0
    tipps = {}
    details = []
    for wort in dict.fromkeys(
        s.strip().casefold() for s in liste.splitlines() if s.strip()
    ):
        treffer = [(a, km) for a, km in lokal if passt(wort, a)]
        gruppen = targets(wort) | {a["gruppe"] for a, _ in treffer}
        tea_groups = gruppen & TEA_RANGE if gruppen <= TEA_RANGE | {"Tee"} else set()
        if tea_groups:
            treffer.sort(
                key=lambda pair: (
                    pair[0]["art"] not in (WOCHE, AKTION, "Kurzaktion"),
                    pair[0]["preis_cent"],
                    pair[1],
                )
            )
            offered = {
                a["gruppe"]
                for a, _ in treffer
                if a["art"] in (WOCHE, AKTION, "Kurzaktion")
            }
            teas.update(tea_groups - offered)

        for k in sorted(gruppen - {None}):
            if k in tea_groups or (k == "Tee" and tea_groups):
                continue
            if k not in refs:
                continue
            if not any(
                a["gruppe"] == k
                and a["art"] != "Beispiel"
                and not a["hinweis"].startswith("Preis aus ")
                and a["grund"] is not None
                and round(a["grund"], 5) < refs[k][0]
                for a, _ in treffer
            ):
                tipps[k] = refs[k]
        if not treffer:
            if tea_groups & packs.keys() and drinkkey(wort) in DG:
                continue
            fehlend.append(wort)
            continue
        a, km = min(
            treffer,
            key=lambda x: (
                bool(tea_groups) and x[0]["art"] not in (WOCHE, AKTION, "Kurzaktion"),
                x[0]["preis_cent"],
                bool(x[0]["hinweis"]),
                x[1],
                x[0]["art"] != AKTION,
            ),
        )
        if len(treffer) > 1:
            details.append((wort, treffer, a))
        key = f"korb_{a['id']}_{wort}"
        korb.append((a, km, key))
        preis, markt = a["preis_cent"], a["markt"]
        gesamt += preis
        if not st.session_state.get(key, False):
            rest += preis
        summen.setdefault(markt, []).append(preis)
        andere = [
            b["preis_cent"]
            for b, _ in treffer
            if b["markt"] != markt
            and b["produkt"].casefold() == a["produkt"].casefold()
            and b["menge"] == a["menge"] != "k. A."
        ]
        if andere:
            sparen += min(andere) - preis
            vergleichbar += 1

    st.subheader("Deine Bestpreise")
    records = (
        reference_rows(db) if any(drink_targets(w) for w in liste.splitlines()) else []
    )
    hints = {}
    for query in liste.splitlines():
        query = query.strip()
        if query.casefold() in fehlend:
            prices = fallback_prices(query, records)
            if prices:
                hints[query] = prices
                fehlend.remove(query.casefold())
    show_fallbacks(hints)
    drink_info(
        records,
        [q for q in liste.splitlines() if not drink_targets(q) <= TEA_RANGE | {"Tee"}],
    )
    if korb:
        with st.container(border=True):
            st.html(
                f'<div class="summe">Gesamt {euro(gesamt)} · Offen {euro(rest)}</div>'
            )
            if vergleichbar:
                st.write(f"Ersparnis für {vergleichbar} Artikel · {euro(sparen)}")
                st.caption(
                    "Gegenüber dem günstigsten anderen Markt bei gleichem Namen und gleicher Menge."
                )
            else:
                st.caption("Keine passenden Vergleichspreise für die Ersparnis.")
            for markt, werte in sorted(summen.items()):
                st.write(f"**{markt}** · {len(werte)} Artikel – {euro(sum(werte))}")
            st.button("Alle Häkchen zurücksetzen", on_click=reset, width="stretch")
        export(korb, fehlend, gesamt, rest, hints)
        for a, km, key in korb:
            karte(a, km, start, key)
    elif hints:
        export(korb, fehlend, gesamt, rest, hints)
    if details:
        with st.expander(
            "Weitere Treffer und Grundpreise",
            expanded=any(
                drinkkey(word) in {"tee", "tees", "teesorten"} for word, _, _ in details
            ),
        ):
            for wort, rows, best in details:
                st.text(wort)
                for item, dist in rows:
                    if item is best:
                        continue
                    gp = item["grund"]
                    extra = (
                        f" · {euro(gp * 100)}/{PRODUCTS[item['gruppe']][1]}"
                        if gp is not None
                        else ""
                    )
                    if item.get("tee_beutel"):
                        extra = f" · {gp * 100:.2f} ct/Beutel".replace(".", ",")
                    st.text(
                        f"{item['produkt']} · {item['menge']} · {euro(item['preis_cent'])}{extra} · {item['markt']} · {item['art']}"
                    )
                    if item["gruppe"] in TEA_RANGE and item["filiale"]:
                        st.caption(
                            f"{item['strasse']}, {item['plz']} Köln · {dist:.1f} km Luftlinie"
                        )
                    if item["warnung"]:
                        st.warning(item["warnung"])
    tea_prices(db, teas, packs, start, heute)
    if tipps:
        st.subheader(
            "Eigenmarken und Einstiegspreise im Umkreis"
            if any(r[2] == "Einstiegspreis" for r in tipps.values())
            else "Eigenmarken im Umkreis"
        )
        st.caption(
            "Kein günstigeres belegtes Angebot in der Auswahl. Richtwerte pro Einheit, keine bestätigten Filialpreise. Packungsgröße und Verfügbarkeit vor Ort prüfen."
        )
        if len(tipps) > 5 and any(k in DRINK_ALIASES for k in tipps):
            with st.expander(f"{len(tipps)} Vergleichspreise anzeigen"):
                for k, ref in tipps.items():
                    tipp(k, ref, start)
        else:
            for k, ref in tipps.items():
                tipp(k, ref, start)
    if fehlend:
        st.info("Kein gültiges Angebot innerhalb von 5 km für " + ", ".join(fehlend))


STANDARD = START
PUNKT = CENTER
LISTE = "Butter\nVollmilch\nWeihnachtsgans"


def meta(db, key, default=None):
    row = db.execute("SELECT wert FROM radar_meta WHERE name=?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def setze(db, key, wert):
    db.execute(
        "INSERT OR REPLACE INTO radar_meta(name,wert) VALUES (?,?)",
        (key, json.dumps(wert)),
    )


def reservieren(db, manuell=False, jetzt=None):
    jetzt = jetzt or datetime.now(BERLIN)
    ts = jetzt.timestamp()
    with db:
        db.execute("BEGIN IMMEDIATE")
        lauf = meta(db, "lauf", 0)
        if 0 < lauf + 300 - ts <= 300:
            return None
        zuletzt = meta(db, "erfolg", 0)
        versuch = meta(db, "versuch", 0)
        if not manuell:
            if (
                0 <= ts - zuletzt < 21600
                and datetime.fromtimestamp(zuletzt, BERLIN).date() == jetzt.date()
            ):
                return None
            if (
                0 <= ts - versuch < 300
                and datetime.fromtimestamp(versuch, BERLIN).date() == jetzt.date()
            ):
                return None
        setze(db, "lauf", ts)
        setze(db, "versuch", ts)
        return ts


def abruf_starten(datei, token, manuell):
    # Der Hintergrundthread verwendet eine eigene SQLite-Verbindung.
    with closing(sqlite3.connect(datei, timeout=20)) as db:
        try:
            status = aktualisieren(db, datetime.fromtimestamp(token, BERLIN).date())
        except Exception:
            status = ["Abruf fehlgeschlagen. Gespeicherte Preise bleiben verfügbar."]
        ok = any("Angebote geprüft" in zeile for zeile in status)
        with db:
            db.execute("BEGIN IMMEDIATE")
            if meta(db, "lauf") == token:
                if ok:
                    setze(db, "erfolg", token)
                setze(db, "bericht", [token, ok, manuell, status])
                setze(db, "lauf", 0)


@st.fragment(run_every=2)
def fortschritt():
    with closing(sqlite3.connect(DB, timeout=15)) as db:
        token = meta(db, "lauf", 0)
    if not 0 <= datetime.now(BERLIN).timestamp() - token < 300:
        st.rerun()
    st.caption("Wochenprospekte werden aktualisiert …")


def autostart(db):
    manuell = st.session_state.pop("abruf_jetzt", False)
    token = reservieren(db, manuell)
    if token is not None:
        Thread(target=abruf_starten, args=(DB, token, manuell), daemon=True).start()
    lauf = meta(db, "lauf", 0)
    if 0 <= datetime.now(BERLIN).timestamp() - lauf < 300:
        st.session_state.wartet = lauf
        fortschritt()
        return
    bericht = meta(db, "bericht")
    if not bericht:
        return
    zeit, ok, manuell, status = bericht
    st.session_state.status = status
    if st.session_state.pop("wartet", None) == zeit or token == zeit:
        if ok and (manuell or not st.session_state.get("filter_gewaehlt")):
            st.session_state.preise = "Web und PDF"
    uhr = datetime.fromtimestamp(zeit, BERLIN)
    if ok:
        art = "" if manuell else "automatisch "
        st.caption(f"Wochenprospekte {art}aktualisiert · {uhr:%d.%m. %H:%M} Uhr")
    else:
        st.caption(
            "Keine neuen Webpreise verfügbar. Gespeicherte Preise bleiben nutzbar."
        )


def manuell_starten():
    st.session_state.abruf_jetzt = True


def filter_gewaehlt():
    st.session_state.filter_gewaehlt = True


def liste_speichern():
    with closing(sqlite3.connect(DB, timeout=15)) as db, db:
        setze(db, "liste", st.session_state.zettel)


def adresse_speichern():
    s = st.session_state
    text = s.wohnort.strip()
    # Eine Änderung der Online-Suchoption allein soll GPS nicht überschreiben.
    if "gps_punkt" in s and text == s.get("gps_adresse", ""):
        return
    try:
        punkt = suche_ort(text, s.exakt)
        s.standort_aktiv = (text, punkt, s.exakt)
        gps_reset()
        s.wohnort = text
    except (ValueError, sqlite3.Error) as e:
        s.ortfehler = str(e) + " Der bisherige Standort bleibt aktiv."


GPS_JS = """
export default function({parentElement, data, setTriggerValue}) {
    const button = parentElement.querySelector("button");
    const auto = data.auto;
    const token = data.token;
    // Keep only request identifiers. A Streamlit rerender can remount the component.
    const state = window.__preisradarGPS ??= {started:null, active:null};
    const request = () => {
        if (auto && state.started === token) return;
        if (auto) state.started = token;
        const id = Symbol();
        state.active = id;
        if (button) {
            button.disabled = true;
            button.textContent = "Standort wird ermittelt …";
        }
        const finish = point => {
            if (state.active !== id) return;
            state.active = null;
            if (button) {
                button.disabled = false;
                button.textContent = "Aktuellen Handy-Standort (GPS) verwenden";
            }
            setTriggerValue("ort", {token, point});
        };
        try {
            if (!window.isSecureContext || !navigator.geolocation ||
                (auto && window.location.protocol !== "https:")) {
                finish(null);
                return;
            }
            navigator.geolocation.getCurrentPosition(
                pos => finish([pos.coords.latitude, pos.coords.longitude]),
                () => finish(null),
                {enableHighAccuracy:true, timeout:10000, maximumAge:0}
            );
        } catch (_) { finish(null); }
    };
    if (auto) request();
    else button.onclick = request;
}
"""


def gps_reset():
    """Ausstehende Standortantworten nach einem manuellen Wechsel verwerfen."""
    s = st.session_state
    s.gps_token = uuid4().hex
    s.gps_auto = False
    task = s.pop("gps_job", None)
    if task is not None:
        task.cancel()
    s.pop("gps_punkt", None)
    s.pop("gps_adresse", None)
    s.pop("gps_feld_aktualisieren", None)
    s.pop("ortfehler", None)


def gps_result(event, auto):
    s = st.session_state
    if not isinstance(event, dict) or event.get("token") != s.gps_token:
        return False
    if auto and not s.gps_auto:
        return False
    s.gps_auto = False
    point = event.get("point")
    if not (
        isinstance(point, list)
        and len(point) == 2
        and all(type(v) in (float, int) and math.isfinite(v) for v in point)
        and inside(*point)
    ):
        # Bei einer erfolglosen Abfrage bleibt der aktive Standort unverändert.
        return False
    gps_reset()
    s.gps_punkt = tuple(point)
    s.gps_feld_aktualisieren = True
    _, _, _, last, lock = resources()
    s.gps_job = reverse_pool().submit(gps_address, tuple(point), last, lock)
    return True


@st.cache_resource
def reverse_pool():
    return ThreadPoolExecutor(max_workers=1)


def gps_address(point, last, lock):
    # Kein geteilter Adresscache. Vorwärts- und Rückwärtssuche teilen das Zeitlimit.
    try:
        payload = nominatim(
            "reverse",
            dict(
                lat=round(point[0], 5), lon=round(point[1], 5), zoom=18, layer="address"
            ),
            last,
            lock,
        )
        a = payload.get("address") or {}
        street = (
            a.get("road")
            or a.get("pedestrian")
            or a.get("square")
            or a.get("footway")
            or a.get("suburb")
            or a.get("neighbourhood")
        )
        house = " ".join(
            filter(None, [street, a.get("house_number") if street else None])
        )
        town = " ".join(
            filter(
                None,
                [a.get("postcode"), a.get("city") or a.get("town") or a.get("village")],
            )
        )
        return (
            ", ".join(filter(None, [house, town])) or payload.get("display_name") or ""
        )
    except (requests.RequestException, ValueError, TypeError, AttributeError):
        return ""


@st.fragment(run_every=1)
def gps_progress():
    s = st.session_state
    job = s.get("gps_job")
    if job is not None and job.done():
        s.pop("gps_job")
        s.gps_adresse = job.result()
        s.gps_feld_aktualisieren = True
        st.rerun()


def gps_start():
    s = st.session_state
    if "gps_token" not in s:
        chosen = "standort_aktiv" in s or "gps_punkt" in s
        if not chosen:
            s.standort_aktiv = (START, CENTER, True)
            s.wohnort = START
            s.exakt = True
        s.setdefault("standort_aktiv", (START, CENTER, True))
        s.gps_token = uuid4().hex
        s.gps_auto = not chosen
    if s.gps_auto:
        # Außerhalb des eingeklappten Standortbereichs sofort montieren.
        auto = st.components.v2.component(
            "preisradar_auto", js=GPS_JS, html="<span hidden></span>"
        )
        event = auto(
            key="gps_start",
            data={"auto": True, "token": s.gps_token},
            on_ort_change=lambda: None,
        ).ort
        if event is not None:
            gps_result(event, True)


def gespeicherten_ort_aktivieren():
    s = st.session_state
    gps_reset()
    s.wohnort, _, s.exakt = s.standort_aktiv


def standortwahl(db):
    s = st.session_state
    adresse_text, punkt, genau = s.standort_aktiv
    if "wohnort" not in s:
        s.wohnort = adresse_text
        s.exakt = genau
    label = adresse_text
    if "gps_punkt" in s:
        if "gps_job" in s:
            gps_progress()
        label = s.get("gps_adresse") or "Aktueller GPS-Standort"
        # Erst vor dem Erzeugen des Widgets ändern, auch nach einem Fragment-Rerun.
        if s.pop("gps_feld_aktualisieren", False):
            s.wohnort = s.get("gps_adresse", "")
    with st.expander("Standort anpassen – aktuell: " + label):
        st.text_input(
            "Adresse, PLZ oder Veedel",
            key="wohnort",
            placeholder="Adresse oder Veedel eingeben",
            on_change=adresse_speichern,
        )
        st.checkbox(
            "Straße online suchen (Stadt Köln / Nominatim)",
            key="exakt",
            on_change=adresse_speichern,
        )
        st.caption(
            "Standort nur für diese Sitzung. Bei GPS-Freigabe erhält Nominatim die Koordinaten zur Adresssuche, Overpass den gerundeten Suchpunkt. PLZ und bekannte Veedel funktionieren offline."
        )
        gps = st.components.v2.component(
            "preisradar_gps",
            js=GPS_JS,
            html='<button type="button">Aktuellen Handy-Standort (GPS) verwenden</button>',
            css="""button {background:#004535;color:#fff;font:800 16px sans-serif;
                border:0;border-radius:12px;width:100%;min-height:46px;padding:10px;cursor:pointer}""",
        )
        event = gps(
            key="gps",
            data={"auto": False, "token": s.gps_token},
            on_ort_change=lambda: None,
        ).ort
        if gps_result(event, False):
            st.rerun()
        if "gps_punkt" in s:
            st.button(
                "Adresse verwenden · " + adresse_text,
                on_click=gespeicherten_ort_aktivieren,
            )
    if s.get("ortfehler"):
        st.caption(s.ortfehler)
    return s.get("gps_punkt", punkt)


def main(db):
    heute = datetime.now(BERLIN).date()
    setup(db, heute)
    st.html("""
    <style>
    .stMain .block-container {max-width:590px;padding:3rem 1rem}
    .stMain .stForm,.stMain [data-testid="stVerticalBlockBorderWrapper"] {border-radius:18px}
    .stMain button[kind],.stMain [data-testid="stFileUploaderDropzone"] button[kind] {
      background:#004535!important;color:white!important;border:0!important;
      border-radius:12px;min-height:46px}
    .stMain button[kind] p,.stMain button[kind] span {color:white!important;font-weight:800!important}
    .stMain button[kind]:hover,.wege a:hover {text-decoration:underline}
    .summe {background:#dff6eb;color:#003d30;font-size:19px;font-weight:800;
      text-align:center;border-radius:12px;padding:15px}
    .fertig,.offen {overflow-wrap:anywhere;line-height:1.75}
    .fertig b,.fertig strong {text-decoration:line-through;opacity:.65}
    .offen strong,.fertig strong {float:right;margin-left:8px;font-size:1.25rem}
    .stMain mark {background:#ffe486;color:#3e2600;font-weight:800;padding:4px;border-radius:6px}
    .wege {display:grid;grid-template-columns:1.4fr 1fr;gap:8px}
    .wege a,.wege a:visited {display:grid;place-items:center;text-align:center;padding:10px;
      min-height:50px;background:#004535;color:#fff!important;border-radius:12px;
      font-size:16px;font-weight:800!important;text-decoration:none}
    .wege a:first-child {background:#102e60}
    </style>""")
    st.title("🛒 Preisradar")
    st.caption("Köln · 5 km Luftlinie · 7 Ketten")
    gps_start()
    autostart(db)
    mobile = st.container()
    start = standortwahl(db)
    umkreis(start)
    with mobile:
        smartphone()
    upload(db, heute)
    with st.container(border=True):
        if "zettel" not in st.session_state:
            st.session_state.zettel = meta(db, "liste", LISTE)
        liste = st.text_area(
            "Ein Artikel pro Zeile", key="zettel", on_change=liste_speichern
        )
        echt = db.execute(
            """SELECT 1 FROM angebote WHERE art NOT IN ('Bestand','Beispiel')
            AND ? BETWEEN gueltig_von AND gueltig_bis LIMIT 1""",
            (heute.isoformat(),),
        ).fetchone()
        optionen = ["Mit Beispielen und Bestand", "Web und PDF", "Nur PDF"]
        if "preise" not in st.session_state:
            st.session_state.preise = optionen[1 if echt else 0]
        auswahl = st.selectbox(
            "Preise", optionen, key="preise", on_change=filter_gewaehlt
        )
        st.caption(
            "Eigenmarkenvergleich mit geschätzten Grundpreisen. Beispiele sind fiktiv. Die Liste wird wie die Angebote gemeinsam gespeichert."
        )
        st.button("Preise vergleichen", type="primary", width="stretch")
    if not liste.strip():
        st.info("Bitte gib einen Artikel ein.")
        return
    einkauf(db, heute, start, liste, auswahl)
    st.caption(
        "Je Zeile ein Packungspreis. Beispiele sind fiktiv. Google Maps startet mit Fußweg. Offline-Auszug via [BBBike](https://download.bbbike.org/osm/bbbike/Koeln/). "
        "Stadt Köln (DL-DE-Zero 2.0) · [© OpenStreetMap](https://www.openstreetmap.org/copyright)"
    )


if __name__ == "__main__":
    st.set_page_config(page_title="Preisradar Köln", page_icon="🛒")
    with closing(sqlite3.connect(DB, timeout=15)) as db:
        db.row_factory = sqlite3.Row
        main(db)

