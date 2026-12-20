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
from urllib.parse import parse_qsl, quote, urlencode, urlsplit
from urllib.request import urlopen

import streamlit as st
from pypdf import PdfReader

# Partnerlinks · Leer lassen, um die jeweilige Anzeige auszublenden.
# Amazon-Suche z. B. https://www.amazon.de/s?tag=DEINE-ID-21
AMAZON_PARTNER_URL = ""
AWIN_PARTNER_URL = ""
UBER_PARTNER_URL = ""
# HTTPS-Partnerlink. Optional {uber_url} für das kodierte Fahrtziel
# oder {lat}, {lon}, {name} nach Vorgabe des Partnerprogramms.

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


import base64
import zlib

MARKETS = (
    CHAINS
    + [
        "Action",
        "TEDi",
        "KiK",
        "KODI",
        "Woolworth",
        "Mäc-Geiz",
        "toom",
        "OBI",
        "BAUHAUS",
        "HORNBACH",
        "Hagebau",
        "Hellweg",
        "Globus Baumarkt",
        "MediaMarkt",
        "Saturn",
        "Expert",
        "Euronics",
    ]
    + [
        "ALDI NORD",
        "Norma",
        "tegut",
        "Denns",
        "ALDI",
        "HIT",
        "Globus",
        "Alnatura",
        "dm",
        "Rossmann",
        "Müller",
        "Douglas",
        "Parfümerie Pieper",
        "Flaconi",
    ]
)
LOGO = base64.b64decode(
    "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"
)


def branding():
    head = st.components.v2.component(
        "preisradar_head",
        html="<span hidden></span>",
        js="""
    export default function({data}) {
        const d=document, icon="data:image/png;base64,"+data;
        function set(tag,attr,key,attrs) {
            let el=d.head.querySelector(tag+"["+attr+"='"+key+"']");
            if (!el) {el=d.createElement(tag);el.setAttribute(attr,key);d.head.appendChild(el);}
            for (const [a,v] of Object.entries(attrs)) el.setAttribute(a,v);
        }
        d.title="Preisradar";
        set("link","rel","icon",{href:icon,type:"image/png",sizes:"512x512"});
        set("link","rel","apple-touch-icon",{href:icon,sizes:"512x512"});
        set("meta","name","apple-mobile-web-app-title",{content:"Preisradar"});
        set("meta","name","application-name",{content:"Preisradar"});
        set("meta","name","theme-color",{content:"#092548"});
        const url=new URL(location.href);
        url.hash="";url.search="";
        const manifest={name:"Preisradar",short_name:"Preisradar",start_url:url.href,
            display:"standalone",theme_color:"#092548",background_color:"#ffffff",
            icons:[{src:icon,sizes:"512x512",type:"image/png"}]};
        set("link","rel","manifest",{href:"data:application/manifest+json,"+encodeURIComponent(JSON.stringify(manifest))});
    }""",
    )
    head(data=base64.b64encode(LOGO).decode(), key="preisradar_logo")


# OSM kann den Verbund in jedem dieser drei Felder führen.
FASHION_TAGS = ("clothes", "boutique", "fashion", "shoes", "fashion_accessories")
LOCAL_MODE = "Lokale Boutique / Modegeschäft"
SNEAKER_SHOPS = {
    "SNIPES": r"snipes",
    "Foot Locker": r"foot *locker",
    "JD Sports": r"jd *sports?",
    "Solebox": r"sole *box",
    "Footkorner": r"foot *korner",
    "KICKZ": r"kickz",
    "BSTN": r"bstn",
    "Sneakersnstuff": r"sneakers? *n *stuff",
    "Sidestep": r"side *step",
    "Skechers": r"skechers",
    "ONYGO": r"onygo",
}
FASHION_RULES = {
    "C&A": r"c *(?:(?:und|and) *)?a",
    "H&M": r"h *(?:(?:und|and) *)?m|hennes (?:und )?mauritz",
    "Zara": "zara",
    "Primark": "primark",
    "Peek & Cloppenburg": r"peek *(?:(?:und|and) *)?cloppenburg|p *c",
    "Takko Fashion": "takko",
    "Ernsting's family": r"ernsting *s(?: *family)?",
    "New Yorker": r"new *yorker",
    "Esprit": "esprit",
    "s.Oliver": r"s *oliver",
    "Mango": "mango",
    "Uniqlo": "uniqlo",
    "Bershka": "bershka",
    "Pull&Bear": r"pull *(?:and *)?bear",
    "Deichmann": "deichmann",
    "Görtz": r"goe?rtz",
    **SNEAKER_SHOPS,
    "TK Maxx": r"tk *maxx",
    "KiK": "kik",
    "Woolworth": "woolworth",
    "Adler": "adler",
}
MARKETS.extend(c for c in FASHION_RULES if c not in MARKETS)


def fashion_chain(text):
    key = normal(text)
    return next(
        (
            chain
            for chain, pattern in FASHION_RULES.items()
            if re.search(r"\b(?:" + pattern + r")\b", key)
        ),
        None,
    )


@lru_cache(maxsize=4096)
def sneaker_chain(name):
    if name in SNEAKER_SHOPS:
        return name
    key = normal(name)
    return next(
        (
            chain
            for chain, pattern in SNEAKER_SHOPS.items()
            if re.search(r"\b(?:" + pattern + r")\b", key)
        ),
        None,
    )


@lru_cache(maxsize=4096)
def sports_shop(name):
    if not name:
        return False
    return bool(
        sneaker_chain(name)
        or re.search(
            r"\b(?:sneakers?|sportschuhe?|sneakerstore|sneakershop|streetwear|sneakerboutique)\b",
            normal(name),
        )
    )


SHOP_FIELDS = ("name", "brand", "operator")
SHOP_TYPES = "perfumery|cosmetics|beauty|drugstore|hairdresser|supermarket|discount|convenience|alcohol|department_store|chemist|hypermarket|variety_store|houseware|clothes|doityourself|hardware|electronics"
SHOP_WORDS = (
    "rewe|nah[ .–—‑-]*kauf|edeka|e[ .–—‑-]*center|"
    "marktkauf|aldi|lidl|netto|penny|kaufland|hit|globus|tegut|norma|alnatura|"
    "denn|dm|rossmann|roßmann|müller|mueller|douglas|pieper|flaconi|"
    "action|tedi|kik|kodi|woolworth|geiz|toom|obi|bauhaus|hornbach|hagebau|hellweg|media[ .-]*markt|saturn|expert|euronics"
)
SHOP_RULES = (
    ("Action", "action"),
    ("TEDi", "tedi"),
    ("KiK", "kik"),
    ("KODI", "kodi"),
    ("Woolworth", "woolworth"),
    ("Mäc-Geiz", "mae?c *geiz"),
    ("toom", "toom"),
    ("OBI", "obi"),
    ("BAUHAUS", "bauhaus"),
    ("HORNBACH", "hornbach"),
    ("Hagebau", "hagebau(?:markt)?"),
    ("Hellweg", "hellweg"),
    ("MediaMarkt", "media *markt"),
    ("Saturn", "saturn"),
    ("Expert", "expert"),
    ("Euronics", "euronics"),
    ("REWE", r"rewe(?:city|center)?|nah *kauf"),
    ("EDEKA", r"edeka|e *center|marktkauf"),
    ("ALDI", r"aldi(?:nord|sued|sud)?"),
    ("Lidl", "lidl"),
    ("Netto", "netto"),
    ("Penny", "penny(?:markt)?"),
    ("Kaufland", "kaufland"),
    ("HIT", "hit"),
    ("Globus", "globus"),
    ("tegut", "tegut"),
    ("Norma", "norma"),
    ("Alnatura", "alnatura"),
    ("Denns", r"denn *s"),
    ("dm", "dm"),
    ("Rossmann", "rossmann"),
    ("Müller", "mueller"),
)


def normalize_chain(tags):
    # Der Ladenname hat Vorrang vor abweichenden Angaben zum Mutterkonzern.
    fields = [normal(tags.get(key) or "") for key in SHOP_FIELDS]
    if any(
        re.search(r"\bglobus *bau(?: *markt)?\b", field)
        or (has(field, "globus") and has(field, "baumarkt"))
        for field in fields
    ):
        return "Globus Baumarkt"
    if tags.get("shop") in ("hardware", "doityourself") and any(
        has(f, "globus") for f in fields
    ):
        return "Globus Baumarkt"
    if tags.get("shop") in {
        "perfumery",
        "cosmetics",
        "beauty",
        "drugstore",
        "chemist",
        "hairdresser",
        "department_store",
        "variety_store",
        "mall",
        "",
    } or not tags.get("shop"):
        for field in fields:
            for chain, pattern in (
                ("Douglas", r"douglas"),
                ("Parfümerie Pieper", r"pieper"),
                ("Flaconi", r"flaconi"),
                ("dm", r"dm(?:drogerie)?"),
                ("Rossmann", "rossmann"),
                ("Müller", "mueller"),
            ):
                if chain in {"dm", "Rossmann", "Müller"} and tags.get("shop") not in {
                    "drugstore",
                    "chemist",
                    "perfumery",
                    "cosmetics",
                    "beauty",
                }:
                    continue
                if re.search(r"\b" + pattern + r"\b", field):
                    return chain
        if tags.get("shop") == "hairdresser":
            return None
    for field in fields:
        if chain := fashion_chain(field):
            return chain
    if tags.get("shop") in FASHION_TAGS:
        return next(
            (
                (tags.get(key) or "").strip()
                for key in SHOP_FIELDS
                if (tags.get(key) or "").strip()
            ),
            LOCAL_MODE,
        )
    candidates = []
    for field in fields:
        for chain, pattern in SHOP_RULES:
            if re.search(r"\b(?:" + pattern + r")\b", field):
                candidates.append(chain)
    if not candidates:
        return None
    # Müller kann auch der Nachname eines selbständigen Kaufmanns sein.
    chain = next((c for c in candidates if c != "Müller"), candidates[0])
    if chain == "ALDI":
        for field in fields:
            if re.search(r"\baldi *nord\b", field):
                return "ALDI NORD"
            if re.search(r"\baldi *s(?:ue|u)d\b", field):
                return "ALDI SÜD"
    return chain


def overpass_query(pos):
    y, x = pos
    # Das gerundete Raster erfordert einen Puffer. nearby prüft genau 5 km.
    shops = f'nwr(around:5900,{y},{x})["shop"~"^({SHOP_TYPES})$"]'
    queries = "".join(f'{shops}["{field}"~"{SHOP_WORDS}",i];' for field in SHOP_FIELDS)
    fashion = "|".join(FASHION_TAGS)
    queries += f'nwr(around:5900,{y},{x})["shop"~"^({fashion})$"];'
    return f"[out:json][timeout:25];({queries});out center;"


STREET_FALLBACK = "Zentrum / Innenstadt"


def missing_street(addr):
    # Frühere SQLite- und Offline-Daten benutzen noch den alten Platzhalter.
    street = (addr or "").split(",", 1)[0].strip()
    return (
        not street
        or street == STREET_FALLBACK
        or bool(re.fullmatch(r"(?:Straße|Adresse) fehlt in OSM", street))
    )


def display_address(addr):
    if missing_street(addr):
        town = (addr or "").partition(",")[2].strip()
        return STREET_FALLBACK + (", " + town if town else "")
    return addr


def store(x):
    t = x.get("tags", {})
    point = x.get("center", x)
    if (
        "lat" not in point
        or "lon" not in point
        or t.get("addr:country", "DE").upper() != "DE"
    ):
        return
    y, x = round(float(point["lat"]), 6), round(float(point["lon"]), 6)
    chain = normalize_chain(t)
    name = next((t[k].strip() for k in SHOP_FIELDS if (t.get(k) or "").strip()), chain)
    if not chain:
        return
    street = t.get("addr:street") or t.get("addr:place", "")
    number = t.get("addr:housenumber", "")
    town = t.get("addr:city") or t.get("addr:town") or t.get("addr:village", "")
    code = t.get("addr:postcode", "")
    if code and not re.fullmatch(r"\d{5}", code):
        code = ""
    address = (
        (f"{street} {number}".strip() or STREET_FALLBACK)
        + ", "
        + f"{code} {town}".strip()
    )
    return chain, address.rstrip(", "), y, x, name


# OSM/BBBike, ODbL. Komprimierte Filialadressen und PLZ-Mittelpunkte.
@st.cache_resource
def offline():
    return json.loads(
        zlib.decompress(
            base64.b64decode(
                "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"
            )
        )
    )


def city_of(a):
    return next(
        (
            a[k]
            for k in ("city", "town", "village", "municipality", "hamlet")
            if a.get(k)
        ),
        "",
    )


def city_key(city):
    return normal(city).replace(" ", "-")


def town_from(shop):
    return re.sub(r"^\d{5}\s*", "", shop[2]).strip()


CENTRES = {
    "muenchen": ("München", 48.13715, 11.57549),
    "marienplatz 80331 muenchen": ("München", 48.13715, 11.57549),
    "berlin": ("Berlin", 52.5200, 13.4050),
    "hamburg": ("Hamburg", 53.55034, 9.9920),
    "koeln": ("Köln", *CENTER),
}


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
# Modellwerte in Cent je Flasche. Keine bestätigten Filialpreise.
STANDARD_PREISE = {
    "Martini": {
        "menge": "0,75 l",
        "cent": {
            "Globus": 799,
            "REWE": 799,
            "EDEKA": 799,
            "Kaufland": 749,
            "Netto": 749,
            "Penny": 749,
            "Lidl": 749,
            "ALDI SÜD": 749,
            "ALDI NORD": 749,
            "ALDI": 749,
        },
    }
}


def martini_name(text):
    return bool(
        re.search(r"\bmartini\b", text, re.I)
        and not re.search(
            r"\b(espresso|cocktail|prosecco|asti|sekt|spumante|brut|floreale|vibrante|spritz|gläser|glas)\b",
            text,
            re.I,
        )
    )


PRODUCTS = {"Martini": (DEPTS[6], "l", {"martini"})}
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


# Packungspreise in Cent. Spalten: Supermarkt, Discounter, Drogerie,
# Non-Food, Baumarkt, Elektronik. "-" bedeutet kein belastbarer Richtwert.
CHANNELS = (
    ("REWE", "EDEKA", "Globus", "Kaufland", "HIT"),
    ("Lidl", "ALDI", "ALDI NORD", "ALDI SÜD", "Netto", "Penny", "Norma"),
    ("dm", "Rossmann", "Müller"),
    ("Action", "TEDi", "KiK", "KODI", "Woolworth", "Mäc-Geiz"),
    ("toom", "OBI", "BAUHAUS", "HORNBACH", "Hagebau", "Hellweg", "Globus Baumarkt"),
    ("MediaMarkt", "Saturn", "Expert", "Euronics"),
)
# Warengruppe | Artikel und Suchvarianten | Verkaufseinheit | Modellwerte
NF_DATA = """Technik|Staubsauger,Bodenstaubsauger,Beutelstaubsauger|1 Stück|6999 5999 - 4999 6999 7999
Technik|Akkusauger,Akku Staubsauger,Akkustaubsauger,Akku Sauger,Stielsauger|1 Stück|8999 7999 - 5999 8999 9999
Technik|Handstaubsauger,Handsauger,Akku Handsauger,Akku Handstaubsauger|1 Stück|2499 1999 - 1499 2499 2999
Küchentechnik|Heißluftfritteuse,Airfryer,Air Fryer,Heißluft Fritteuse,Heißluftfriteuse|1 Stück · ca. 4 l|4999 3999 - 3499 - 4999
Küchentechnik|Wasserkocher,Wasser Kocher|1 Stück · ca. 1,7 l|1699 1299 - 999 - 1499
Küchentechnik|Kaffeemaschine,Filterkaffeemaschine,Kaffee Maschine,Filter Kaffeemaschine|1 Stück|2499 1999 - 1799 - 2499
Küchentechnik|Toaster,Doppelschlitztoaster,Langschlitztoaster|1 Stück|1699 1499 - 1199 - 1799
Küchentechnik|Mikrowelle,Mikrowellenherd|1 Stück · ca. 20 l|6999 5999 - - - 6999
Technik|Föhn,Fön,Haartrockner,Haarföhn,Haarfön|1 Stück|1499 1299 1499 999 - 1599
Technik|Kopfhörer,Headphones,Over Ear,Headset|1 Stück|1499 1299 999 699 - 1499
Technik|In-Ear Kopfhörer,In Ear,InEar,Earbuds,Ohrhörer|1 Paar|1299 999 899 499 - 1299
Technik|Bluetooth Lautsprecher,Bluetooth Box,Bluetooth Speaker,Bluetoothlautsprecher,Bluetoothbox|1 Stück|1999 1499 1499 999 1999 1999
Technik|Powerbank,Power Bank,Zusatzakku|10.000 mAh|1699 1499 1499 999 1999 1699
Technik|Ladekabel,USB C Kabel,USB Kabel,USB C Ladekabel,USB C Datenkabel,USBC Kabel|1 m|599 399 495 199 699 599
Technik|Ladegerät,USB Ladegerät,Netzteil,Schnellladegerät,USB C Ladegerät|1 Stück · 20 W|999 799 895 599 1299 1299
Technik|Steckdosenleiste,Mehrfachsteckdose,Steckdosenverteiler|3-fach|599 499 - 399 499 699
Technik|LED-Lampe,LED Leuchtmittel,LED Birne,LED Lampe,LED Glühbirne,LED Leuchte|1 Stück · E27|249 199 245 149 199 299
Technik|Smart Home Lampe,Smart Lampe,Smart Bulb,WLAN Lampe,Smart LED Lampe,Smarte Lampe|1 Stück · E27|999 799 - 599 999 1299
Technik|Batterien AA,AA Batterien,AA Batterie,Mignon,LR6,AA|4 Stück|199 169 195 119 199 249
Technik|Batterien AAA,AAA Batterien,AAA Batterie,Micro Batterien,LR03,AAA|4 Stück|199 169 195 119 199 249
Küche|Bratpfanne,Pfanne,Bratpfannen,Antihaftpfanne|28 cm|1699 1499 - 999 1999 -
Haushalt|Müllbeutel,Müllsäcke,Müllsack,Abfallbeutel|20 × 35 l|149 129 135 119 199 -
Küche|Frischhaltedosen,Frischhaltedose,Vorratsdosen,Vorratsdose|3er-Set|499 399 395 249 - -
Küche|Backpapier,Backpapierzuschnitte|20 Bögen|149 129 145 119 - -
Küche|Alufolie,Aluminiumfolie|10 m|199 179 195 149 - -
Reinigung|Spülschwämme,Spülschwamm,Topfschwämme,Topfschwamm|6 Stück|119 99 95 89 149 -
Reinigung|Mikrofasertücher,Mikrofasertuch,Microfasertücher,Microfasertuch,Microfaser Tücher|3 Stück|249 199 195 149 299 -
Textilien|Geschirrtücher,Geschirrtuch,Küchentücher aus Baumwolle|2 Stück|399 349 395 249 - -
Haushalt|Wäschekorb,Wäschekörbe,Wäschewanne|1 Stück · ca. 40 l|999 799 995 699 1199 -
Werkzeug|Akkuschrauber,Akku Schrauber,Bohrschrauber,Akkubohrschrauber,Akku Bohrschrauber|1 Stück · 12 V|3999 3499 - 2999 3999 -
Werkzeug|Klebeband,Packband,Paketband,Gewebeband|1 Rolle · 50 m|249 199 195 129 249 -
Reinigung|Allzweckreiniger,Universalreiniger|1 l|149 129 125 119 199 -
Textilien|Socken,Strümpfe|3 Paar|499 399 - 349 - -
Textilien|T-Shirt,Tshirt,T Shirt|1 Stück|599 499 - 399 - -"""

# Beispiele für Sortimentsmarken (auch Herstellermarken). Keine Bestandszusage.
NF_BRANDS = {
    "REWE": "ja!",
    "EDEKA": "Gut & Günstig",
    "Kaufland": "K-Classic / Switch On",
    "Globus": "Globus / Korrekt",
    "Lidl": "Silvercrest / Parkside / Livarno / W5",
    "ALDI": "Ambiano / Medion / Tandil / Workzone",
    "Netto": "Grundig / Beem / Elta",
    "Penny": "Grundig / Beem / Elta",
    "dm": "Profissimo / Denkmit",
    "Rossmann": "Rubin / Domol",
    "Action": "Grundig / Maxxmee / Lab31 / LSC Smart Connect",
    "toom": "toom",
    "OBI": "LUX-TOOLS",
    "BAUHAUS": "Wisent / Alpha Tools",
}
NF_BRANDS["ALDI SÜD"] = NF_BRANDS["ALDI NORD"] = NF_BRANDS["ALDI"]
NF_NAMES = {
    b
    for names in NF_BRANDS.values()
    for b in names.split(" / ")
    if b not in {"ja!", "Gut & Günstig", "Globus", "Korrekt", "K-Classic"}
}
NF_NAMES.update(["Silver Crest", "SwitchOn", "LSC", "Work Zone"])

BATTERY_BRANDS = {
    "REWE": "ja!",
    "EDEKA": "Gut & Günstig",
    "Lidl": "Aerocell",
    "ALDI": "Activ Energy",
    "ALDI NORD": "Activ Energy",
    "ALDI SÜD": "Activ Energy",
    "Kaufland": "K-Classic",
    "Globus": "Korrekt",
    "dm": "Paradiso",
    "Rossmann": "Rubin",
    "Netto": "Netto Marken-Discount Eigenmarke",
    "Penny": "Penny Eigenmarke",
}
# Modellpreise für vier Alkaline-Zellen in Cent. Keine Live-Preise.
BATTERY_CENTS = {
    "REWE": 199,
    "EDEKA": 199,
    "Lidl": 169,
    "ALDI": 169,
    "ALDI NORD": 169,
    "ALDI SÜD": 169,
    "Kaufland": 179,
    "Globus": 189,
    "dm": 195,
    "Rossmann": 199,
    "Netto": 179,
    "Penny": 179,
    "Action": 119,
    "TEDi": 150,
    "KiK": 149,
    "KODI": 149,
    "Woolworth": 150,
    "Mäc-Geiz": 149,
    "toom": 249,
    "OBI": 249,
    "BAUHAUS": 199,
    "HORNBACH": 199,
    "Hagebau": 229,
    "Hellweg": 229,
    "Globus Baumarkt": 199,
}


def nf_brand(chain, item, dept):
    if item in ("Batterien AA", "Batterien AAA") and chain in BATTERY_BRANDS:
        return BATTERY_BRANDS[chain]
    if chain == "Lidl":
        return {
            "Technik": "Silvercrest",
            "Werkzeug": "Parkside",
            "Küchentechnik": "Silvercrest",
            "Reinigung": "W5",
        }.get(dept, "Livarno")
    if chain.startswith("ALDI"):
        return {
            "Technik": "Medion",
            "Werkzeug": "Workzone",
            "Küchentechnik": "Ambiano",
            "Reinigung": "Tandil",
        }.get(dept, "ALDI Eigenmarke")
    if chain == "Kaufland":
        return "Switch On" if dept in ("Technik", "Küchentechnik") else "K-Classic"
    if chain == "Globus":
        return "Korrekt" if dept in ("Reinigung", "Haushalt", "Küche") else "Globus"
    if chain == "dm":
        return "Denkmit" if dept == "Reinigung" else "Profissimo"
    if chain == "Rossmann":
        return "Domol" if dept == "Reinigung" else "Rubin"
    if chain == "Action":
        if item == "Smart Home Lampe":
            return "LSC Smart Connect"
        return {"Technik": "Grundig / Lab31", "Küchentechnik": "Maxxmee"}.get(
            dept, "Action"
        )
    if chain in ("Netto", "Penny"):
        return BATTERY_BRANDS[chain]
    return NF_BRANDS.get(chain, chain)


NF_TERMS = {}
NF_GROUPS = {}
for line in NF_DATA.splitlines():
    dept, terms, size, prices = line.split("|")
    item = terms.split(",")[0]
    NF_TERMS[item] = terms.split(",")
    NF_GROUPS[item] = dept
    PRODUCTS[item] = (dept, "Stück", set())
    cents = {
        c: int(p)
        for channel, p in zip(CHANNELS, prices.split())
        if p != "-"
        for c in channel
    }
    # Bei fehlendem Branchenwert dient der Median des Artikels als
    # Vergleichsmaßstab. Daraus folgt keine Verfügbarkeit bei dieser Kette.
    comparison = set()
    typical = round(median([int(p) for p in prices.split() if p != "-"]))
    for channel in CHANNELS[:5]:
        for chain in channel:
            if chain not in cents:
                cents[chain] = typical
                comparison.add(chain)
    if dept == "Küchentechnik" or "sauger" in item.lower():
        for chain in ("TEDi", "KiK", "Mäc-Geiz", "REWE", "EDEKA"):
            comparison.add(chain)
            cents[chain] = typical
    if item in ("Batterien AA", "Batterien AAA"):
        cents.update(BATTERY_CENTS)
    names = {c: nf_brand(c, item, dept) for c in cents}
    STANDARD_PREISE[item] = dict(
        menge=size, cent=cents, marken=names, vergleich=comparison
    )
# Kleidung: je Zeile Modellpreise in Cent vom Einstieg bis zur höheren Preisklasse.
# Es werden ausschließlich Filialen aus der laufenden Umkreissuche zugeordnet.
MODE_LABELS = {
    "C&A": (2, "Clockhouse / Angelo Litrico / Yessica / Rodeo"),
    "H&M": (2, "H&M Basics / Divided / L.O.G.G."),
    "Zara": (3, "Zara"),
    "Primark": (0, "Primark Essentials"),
    "Peek & Cloppenburg": (4, "Review / Jake*s / McNeal"),
    "Takko Fashion": (1, "Crash One / Colours of the World / Chapter"),
    "Ernsting's family": (1, "Yigga / Gina Benotti / VanVaan"),
    "New Yorker": (1, "FSBN / FB Sister / Smog / Amisu"),
    "Esprit": (3, "Esprit"),
    "s.Oliver": (3, "s.Oliver"),
    "Mango": (3, "Mango"),
    "Uniqlo": (2, "Uniqlo"),
    "Bershka": (2, "Bershka"),
    "Pull&Bear": (2, "Pull&Bear"),
    "Deichmann": (1, "Graceland / Victory / Venice / 5th Avenue"),
    "Görtz": (4, "Görtz"),
    **{chain: (4, chain) for chain in SNEAKER_SHOPS},
    "TK Maxx": (2, "Marken-Restposten / Richtpreis"),
    "KiK": (0, "Ergee / KiK Basics"),
    "Woolworth": (0, "Woolworth Basics"),
    "Adler": (2, "Adler"),
    "Lidl": (0, "Esmara / Livergy / Crivit"),
    "ALDI": (0, "Crane / Up2Fashion / Blue Motion"),
}
MODE_LABELS["ALDI NORD"] = MODE_LABELS["ALDI SÜD"] = MODE_LABELS["ALDI"]
MODE_DATA = """Hose,Hosen,Stoffhose,Stoffhosen,Chino,Chinos|1 Stück|1299 1999 2499 3999 4999
Jeans,Jeanshose,Jeanshosen,Jeans Hose,Jeans Hosen,Denim Jeans|1 Stück|1499 1999 2999 3999 5999
Jacke,Jacken,Übergangsjacke,Übergangsjacken,Steppjacke,Steppjacken,Regenjacke,Regenjacken,Cardigan,Cardigans,Blazer,Jeansjacke,Jeansjacken,Bomberjacke,Bomberjacken|1 Stück|1999 2999 3999 5999 7999
Winterjacke,Winterjacken,Winter Jacke,Winter Jacken,Parka,Parkas,Daunenjacken,Daunenjacke|1 Stück|2999 3999 5999 7999 9999
Mantel,Mäntel,Wintermantel,Wintermäntel,Trenchcoat,Trenchcoats|1 Stück|2999 3999 5999 8999 11999
Socken,Socke,Strümpfe,Strumpf,Sportsocken,Sneakersocken,Tennissocken|3 Paar|349 499 699 999 1299
T-Shirt,T-Shirts,Tshirt,Tshirts,T Shirt,T Shirts,Shirts,Shirt,Basicshirt,Basicshirts|1 Stück|399 599 799 1299 1999
Shorts,Short,Bermudas,Bermuda,kurze Hose,kurze Hosen,Jeansshorts|1 Stück|799 999 1499 2299 2999
Pullover,Pullovern,Pulli,Pullis,Strickpullover,Strickpulli,Strickpullis,Strick Pullover,Rollkragenpullover,Rollkragenpullovern,Rollkragenpulli,Rollkragenpullis,Rollkragen Pullover,Rollkragen Pulli,Rolli,Rollis,Turtleneck,Turtlenecks|1 Stück|1299 1699 1999 2999 4999
Hoodie,Hoodies,Kapuzenpullover,Kapuzensweatshirt,Hoody|1 Stück|1299 1999 2499 3499 4999
Sweatshirt,Sweatshirts,Sweater,Sweat Shirt|1 Stück|999 1499 1999 2999 3999
Unterwäsche,Unterhose,Unterhosen,Slips,Slip,Unterhemd,Unterhemden|2er-Pack|499 699 999 1299 1799
Boxershorts,Boxershort,Boxer Shorts,Boxer,Retropants|2er-Pack|599 799 1199 1599 1999
Schuhe,Schuh,Halbschuhe,Halbschuh,Freizeitschuhe,Freizeitschuh,Schuhen,Halbschuhen,Hausschuhe,Hausschuh,Schnürschuh,Schnürschuhe,Schnürschuhen,Loafer,Slipper,Pumps,Ballerina,Ballerinas,Mokassin,Mokassins,Anzugschuh,Anzugschuhe,Anzugschuhen,Businessschuh,Businessschuhe,Fußballschuh,Fußballschuhe,Wanderschuh,Wanderschuhe,Wildlederschuh,Wildlederschuhe,Oxford Schuhe,High Heels|1 Paar|1499 2499 3499 4999 6999
Sneaker,Sneakers,Turnschuhe,Turnschuh,Sportschuhe,Sportschuh,Laufschuhe,Laufschuh,Sneakern,Turnschuhen,Sportschuhen,Laufschuhen|1 Paar|1699 2999 3999 5999 7999
Stiefel,Stiefeln,Stiefelette,Stiefeletten,Winterstiefel,Boots,Ankle Boot,Ankle Boots,Chelsea Boot,Chelsea Boots,Schnürstiefel|1 Paar|1999 3499 4999 6999 9999
Sandalen,Sandale,Badeschuhe,Flip Flops|1 Paar|799 1499 1999 2999 3999
Mütze,Mützen,Beanie,Beanies,Strickmütze,Strickmützen,Wollmütze,Wollmützen|1 Stück|399 599 799 1299 1999
Schal,Schals,Halstuch,Halstücher,Strickschal,Winterschal|1 Stück|499 799 999 1599 1999
Handschuhe,Handschuh,Fäustlinge|1 Paar|399 599 999 1499 1999
Hemd,Hemden,Oberhemd,Oberhemden,Freizeithemd|1 Stück|999 1499 1999 2999 3999
Bluse,Blusen,Hemdbluse,Hemdblusen|1 Stück|999 1499 1999 2999 3999
Kleid,Kleider,Sommerkleid,Sommerkleider,Abendkleid,Abendkleider|1 Stück|1299 1999 2499 3999 5999
Rock,Röcke,Jeansrock,Jeansröcke|1 Stück|999 1499 1999 2999 3999
Leggings,Leggins,Sportleggings|1 Stück|599 999 1299 1999 2999
Jogginghose,Jogginghosen,Sporthose,Sporthosen,Trainingshose,Trainingshosen|1 Stück|999 1499 1999 2999 3999
Gürtel,Ledergürtel|1 Stück|499 799 999 1499 2499
Tasche,Taschen,Handtasche,Handtaschen,Umhängetasche,Umhängetaschen,Shopper,Schultertasche,Schultertaschen|1 Stück|999 1499 1999 2999 4999
Bademode,Badehose,Badehosen,Badeanzug,Badeanzüge,Bikini,Bikinis|1 Stück|799 1299 1999 2499 3499
Tanktop,Tanktops,Spaghettitop,Spaghettitops|1 Stück|349 499 699 999 1499"""
MODE_ITEMS = set()
FOOTWEAR = {"Schuhe", "Sneaker", "Stiefel", "Sandalen"}
ACCESSORIES = {"Mütze", "Schal", "Handschuhe", "Gürtel", "Tasche"}
STREETWEAR = {
    "Sneaker",
    "Hoodie",
    "Sweatshirt",
    "T-Shirt",
    "Jogginghose",
    "Shorts",
    "Tanktop",
}
SPORTS_RANGE = FOOTWEAR | STREETWEAR
for line in MODE_DATA.splitlines():
    names, size, values = line.split("|")
    item = names.split(",")[0]
    MODE_ITEMS.add(item)
    NF_TERMS[item] = names.split(",")
    NF_GROUPS[item] = "Mode"
    PRODUCTS[item] = ("Kleidung, Schuhe & Mode", "Stück", set())
    cents = {}
    brands = {}
    for chain, (tier, brand) in MODE_LABELS.items():
        if chain in ("Deichmann", "Görtz") and item not in FOOTWEAR | {
            "Socken",
            "Tasche",
            "Gürtel",
        }:
            continue
        if chain in SNEAKER_SHOPS and item not in SPORTS_RANGE:
            continue
        cents[chain] = int(values.split()[tier])
        brands[chain] = brand
    STANDARD_PREISE[item] = dict(menge=size, cent=cents, marken=brands, vergleich=set())

MODE_GROUPS = {
    "mode": MODE_ITEMS,
    "schuhmode": FOOTWEAR,
    "strickwaren": {
        "Pullover",
        "Jacke",
        "Kleid",
        "Schal",
        "Mütze",
        "Handschuhe",
        "Socken",
    },
    "streetwear": STREETWEAR,
    "street wear": STREETWEAR,
    "sportschuhe": {"Sneaker"},
    "kleidung": MODE_ITEMS - FOOTWEAR - ACCESSORIES,
    "bekleidung": MODE_ITEMS - FOOTWEAR - ACCESSORIES,
    "schuhe": FOOTWEAR,
    "accessoires": ACCESSORIES,
    "boutiquen": MODE_ITEMS,
    "boutique": MODE_ITEMS,
    "wintermode": {
        "Winterjacke",
        "Pullover",
        "Mütze",
        "Schal",
        "Handschuhe",
        "Stiefel",
        "Mantel",
    },
    "sommermode": {"T-Shirt", "Shorts", "Kleid", "Tanktop", "Sandalen", "Bademode"},
}
MODE_RELATED = {
    "Hose": {"Hose", "Jeans", "Jogginghose", "Shorts"},
    "Jacke": {"Jacke", "Winterjacke"},
    "Pullover": {"Pullover", "Hoodie", "Sweatshirt"},
    "Unterwäsche": {"Unterwäsche", "Boxershorts"},
    "Schuhe": FOOTWEAR,
}


def seasonal(item, today):
    if today.month in (10, 11, 12, 1, 2, 3):
        return item in MODE_GROUPS["wintermode"]
    return item in MODE_GROUPS["sommermode"]


# Packungsrichtwerte in Cent, in der Reihenfolge von BEAUTY_LINKS.
BEAUTY_LINKS = {
    "dm": "https://www.dm.de/services/unsere-apps/dm-app",
    "Rossmann": "https://www.rossmann.de/de/angebote/m/angebote",
    "Müller": "https://www.mueller.de/aktuelles/prospekte/",
    "Douglas": "https://www.douglas.de/de/cp/angebote/angebote",
    "Parfümerie Pieper": "https://www.pieper.de/sale",
    "Flaconi": "https://www.flaconi.de/kategorie/sale/",
}
CARE_BRANDS = {
    "pflege": ("Balea", "ISANA", "AVEO", "Douglas Collection"),
    "natur": ("alverde", "Alterra", "CadeaVera", "Douglas Collection"),
    "zahn": ("Dontodent", "Prokudent", "SensiDent"),
    "sonne": ("SUNDANCE", "Sunozon", "Lavozon"),
    "baby": ("babylove", "Babydream", "Beauty Baby"),
    "waschen": ("Denkmit", "domol", "Blink"),
    "papier": ("Sanft & Sicher", "alouette", "Soft Star"),
    "makeup": (
        "trend !t up",
        "Rival loves me",
        "Sortimentsvergleich",
        "Douglas Collection",
    ),
    "duft": (
        "Sortimentsvergleich",
        "Sortimentsvergleich",
        "Sortimentsvergleich",
        "Douglas Collection",
    ),
}
BEAUTY_DATA = """pflege|Shampoo,Haarshampoo,Haarwäsche,Shampoos|300 ml|85 89 95 799 1099 999
pflege|Spülung,Haarspülung,Conditioner|200 ml|95 99 99 799 1099 999
pflege|Duschgel,Duschbad,Duschcreme,Dusche,Dusch Gel|250 ml|65 69 75 599 899 799
pflege|Deodorant,Deo,Deospray,Deo Spray,Deoroller,Deo Roll On,Deostick,Antitranspirant|150 ml|95 99 99 699 999 899
pflege|Handcreme,Hand Creme|100 ml|95 99 99 499 799 699
pflege|Bodylotion,Körperlotion,Body Lotion|250 ml|149 149 159 699 999 899
pflege|Flüssigseife,Handseife,Seife|300 ml|85 89 95 599 899 799
natur|Gesichtscreme,Tagescreme,Nachtcreme,Feuchtigkeitscreme,Gesichtspflege,Gesichts Creme|50 ml|345 349 299 1299 1999 1499
natur|Gesichtsserum,Serum|30 ml|595 599 499 1499 1999 1799
natur|Waschgel,Gesichtsreinigung,Reinigungsgel|150 ml|295 299 249 899 1299 1099
sonne|Sonnencreme,Sonnenmilch,Sonnenschutz,Sonnenspray,Sonnen Creme|200 ml|495 499 499 1499 1999 1799
zahn|Zahnpasta,Zahncreme,Zahn Creme,Zahn Pasta|125 ml|75 79 79
zahn|Mundspülung,Mundwasser|500 ml|145 149 149
waschen|Waschmittel,Vollwaschmittel,Colorwaschmittel,Feinwaschmittel,Waschpulver,Flüssigwaschmittel|20 Waschladungen|365 379 399
waschen|Weichspüler|1 l|125 129 139
waschen|Spülmittel,Handspülmittel,Geschirrspülmittel|500 ml|85 89 95
papier|Toilettenpapier,Klopapier,WC Papier,Toiletten Papier,Klo Papier|8 Rollen|295 299 319
baby|Windeln,Windel,Babywindeln,Einwegwindeln|30 Stück|545 549 569
baby|Feuchttücher,Babyfeuchttücher|80 Stück|125 129 139
makeup|Mascara,Wimperntusche|1 Stück|295 299 399 999 1499 1299
makeup|Lippenstift,Lipstick|1 Stück|295 299 399 999 1499 1299
makeup|Foundation,Makeup,Make Up|30 ml|495 499 599 1499 2499 1999
duft|Parfüm,Parfum,Parfums,Parfüms,Duft,Düfte,Parfümerie,Parfumerie|50 ml|995 999 1299 1999 2999 2499
duft|Eau de Parfum,Eau de Parfüm,EdP,Eau de Parfume|50 ml|1295 1299 1499 2499 3499 2999
duft|Eau de Toilette,EdT|50 ml|795 799 999 1799 2499 1999
duft|Herrenduft,Herrendüfte,Herrenparfum,Herrenparfüm,Herren Duft|50 ml|895 899 1199 1999 2999 2499
duft|Damenduft,Damendüfte,Damenparfum,Damenparfüm,Damen Duft|50 ml|995 999 1299 1999 2999 2499"""
BEAUTY = {}
for line in BEAUTY_DATA.splitlines():
    kind, terms, size, values = line.split("|")
    title = terms.split(",")[0]
    BEAUTY[title] = kind
    NF_TERMS[title] = terms.split(",")
    NF_GROUPS[title] = (
        "Parfüm / Kosmetik"
        if kind in {"duft", "natur", "makeup", "sonne"}
        else "Drogerie"
    )
    PRODUCTS[title] = (NF_GROUPS[title], "l" if size.endswith("l") else "Stück", set())
    cents = dict(zip(BEAUTY_LINKS, map(int, values.split())))
    brands = dict(zip(BEAUTY_LINKS, CARE_BRANDS[kind]))
    STANDARD_PREISE[title] = dict(menge=size, cent=cents, marken=brands)
BEAUTY_GROUPS = {
    "drogerie": set(BEAUTY),
    "kosmetik": {k for k in BEAUTY if BEAUTY[k] in {"makeup", "natur", "sonne"}},
    "parfuem kosmetik": {
        k for k in BEAUTY if BEAUTY[k] in {"duft", "makeup", "natur", "sonne"}
    },
}
BEAUTY_GROUPS["parfum kosmetik"] = BEAUTY_GROUPS["parfuem kosmetik"]

NF_INDEX = {
    normal(alias): item for item, aliases in NF_TERMS.items() for alias in aliases
}
NF_PATTERN = re.compile(
    r"\b(?:"
    + "|".join(re.escape(x) for x in sorted(NF_INDEX, key=len, reverse=True))
    + r")\b"
)
NF_BROAD = {
    "non food": set(NF_TERMS),
    "nonfood": set(NF_TERMS),
    "haushalt": {k for k, d in NF_GROUPS.items() if d not in ("Werkzeug", "Technik")},
    "kueche": {k for k, d in NF_GROUPS.items() if d.startswith("Küche")},
    "technik": {k for k, d in NF_GROUPS.items() if d in ("Technik", "Küchentechnik")},
    "batterie": {"Batterien AA", "Batterien AAA"},
    "batterien": {"Batterien AA", "Batterien AAA"},
    "batterien aa aaa": {"Batterien AA", "Batterien AAA"},
    "batterien aaa aa": {"Batterien AA", "Batterien AAA"},
    "aa aaa batterien": {"Batterien AA", "Batterien AAA"},
    "aaa aa batterien": {"Batterien AA", "Batterien AAA"},
    "staubsauger": {"Staubsauger", "Akkusauger", "Handstaubsauger"},
    "kopfhoerer": {"Kopfhörer", "In-Ear Kopfhörer"},
}
NF_BROAD["elektronik"] = NF_BROAD["technik"]
NF_BROAD.update(MODE_GROUPS)
for dept in ("Werkzeug", "Textilien", "Reinigung"):
    NF_BROAD[normal(dept)] = {k for k, d in NF_GROUPS.items() if d == dept}


NF_BROAD["textilien"].update({"Socken", "T-Shirt"})
NF_BROAD["haushalt"] -= MODE_ITEMS | set(BEAUTY)
for group in ("nonfood", "non food"):
    NF_BROAD[group] -= set(BEAUTY)
NF_BROAD.update(BEAUTY_GROUPS)
NF_BROAD["kleidung schuhe mode"] = MODE_ITEMS


def nf_key(text):
    return re.sub(r"\bbat{1,2}erie(n?)\b", r"batterie\1", normal(text))


# Modesuche: Nur vor einem bekannten Kleidungsstück dürfen Wörter zerlegt
# werden. So bleiben „Rotwein“, „Lederpflege“ und „Stricknadeln“ unberührt.
STYLE_WORDS = {}
for color in "braun schwarz weiss blau rot grau gruen gelb rosa pink lila violett orange tuerkis oliv creme anthrazit bordeaux".split():
    for tone in ("", "hell", "dunkel"):
        for ending in ("", "e", "er", "es", "en", "em"):
            STYLE_WORDS[tone + color + ending] = tone + color
STYLE_WORDS.update(
    {word: "beige" for word in ("beige", "beigen", "beiger", "beiges", "beigem")}
)
for feature, forms in {
    "braun": "brown",
    "schwarz": "black",
    "weiss": "white",
    "grau": "grey gray",
    "blau": "blue",
    "dunkelblau": "navy marineblau",
    "rot": "red",
    "gruen": "green",
    "leder": "leder echtleder wildleder glattleder rauleder veloursleder nappaleder rindsleder rindleder leather",
    "kunstleder": "kunstleder lederoptik lederimitat lederlook lederersatz",
    "strick": "strick feinstrick grobstrick gestrickt gestrickte gestrickter gestrickten gestricktes gestricktem knit knitwear cardigan cardigans",
    "oversize": "oversize oversized oversizefit",
    "rollkragen": "rollkragen rolli rollis turtleneck turtlenecks",
    "wolle": "woll wolle wollene wollener wollenen wollenes wool",
    "baumwolle": "baumwolle baumwoll cotton",
    "leinen": "leinen linen",
}.items():
    STYLE_WORDS.update({word: feature for word in forms.split()})

STYLE_AUDIENCE = {
    "herren": "herren",
    "mann": "herren",
    "maenner": "herren",
    "damen": "damen",
    "frauen": "damen",
    "kinder": "kinder",
    "maedchen": "kinder",
    "jungen": "kinder",
    "baby": "baby",
}
STYLE_NOUNS = {
    term for term, item in NF_INDEX.items() if item in MODE_ITEMS and " " not in term
}
STYLE_NOUNS.update(MODE_GROUPS)
STYLE_PREFIX = re.compile(
    "(?:"
    + "|".join(
        sorted(
            set(STYLE_AUDIENCE)
            | {
                "sport",
                "leder",
                "echtleder",
                "kunstleder",
                "wildleder",
                "glattleder",
                "rauleder",
                "veloursleder",
                "nappaleder",
                "rindsleder",
                "rindleder",
                "strick",
                "feinstrick",
                "grobstrick",
                "rollkragen",
                "oversize",
                "oversized",
                "woll",
                "baumwoll",
                "leinen",
            },
            key=lambda word: (-len(word), word),
        )
    )
    + ")"
)


def split_style_word(word):
    rest = result = word
    parts = []
    for _ in range(4):
        if rest in {"sportschuh", "sportschuhe", "sportschuhen"}:
            break
        prefix = STYLE_PREFIX.match(rest)
        if not prefix:
            break
        parts.append(prefix[0])
        rest = rest[prefix.end() :]
        if rest in STYLE_NOUNS:
            result = " ".join(parts + [rest])

    return result


@lru_cache(maxsize=4096)
def style_parts(text):
    key = nf_key(text)
    key = re.sub(r"\broll kragen(?=\b|pull)", "rollkragen", key)
    key = re.sub(r"\bturtle neck\b", "turtleneck", key)
    key = re.sub(r"\b(damen|herren|kinder)(oversized?|strick|leder)\b", r"\1 \2", key)
    key = re.sub(r"\b(?:kein|ohne) (?:echtes )?leder\b", "lederfrei", key)
    key = re.sub(
        r"\b(?:kunst leder|leder (?:imitat|optik|look)|lederimitat|lederoptik|lederlook|vegan(?:e|em|en|er|es)? leder|faux leather|pu leder)\b",
        "kunstleder",
        key,
    )
    key = re.sub(r"\bover size(?:d)?\b", "oversize", key)
    key = re.sub(
        r"\b(hell|dunkel) (braun|blau|rot|grau|gruen|gelb|rosa|lila)(e|en|er|es|em)?\b",
        r"\1\2\3",
        key,
    )
    expanded = " ".join(split_style_word(word) for word in key.split())
    words = expanded.split()
    features = frozenset(STYLE_WORDS[word] for word in words if word in STYLE_WORDS)
    audience = frozenset(
        STYLE_AUDIENCE[word] for word in words if word in STYLE_AUDIENCE
    )
    core = " ".join(
        word for word in words if word not in STYLE_WORDS and word not in STYLE_AUDIENCE
    )
    return expanded, features, audience, core


def style_matches(query, product):
    _, required, audience, _ = style_parts(query)
    _, found, offered, _ = style_parts(product)
    if audience and offered and audience.isdisjoint(offered):
        return False
    # Ein dunkler Blauton erfüllt „blau“. Umgekehrt ist der Farbton unbestätigt.
    available = found | {re.sub(r"^(?:hell|dunkel)", "", feature) for feature in found}
    return required <= available


def style_groups(text):
    _, features, _, core = style_parts(text)
    group = MODE_GROUPS.get(core)
    if group is None and (
        core or not features or features <= {"orange", "creme", "bordeaux"}
    ):
        return set()
    # Reine Stilbegriffe sind eine Stöbersuche, keine Warenkorbposition.
    items = (group or MODE_ITEMS).copy()
    for feature, selection in (
        ("rollkragen", {"Pullover"}),
        (
            "leder",
            FOOTWEAR
            | {"Gürtel", "Tasche", "Jacke", "Handschuhe", "Hose", "Rock", "Mantel"},
        ),
        (
            "kunstleder",
            FOOTWEAR | {"Gürtel", "Tasche", "Jacke", "Hose", "Rock", "Mantel"},
        ),
        (
            "strick",
            {"Pullover", "Jacke", "Schal", "Mütze", "Handschuhe", "Kleid", "Socken"},
        ),
        (
            "oversize",
            {
                "T-Shirt",
                "Hoodie",
                "Pullover",
                "Sweatshirt",
                "Hemd",
                "Bluse",
                "Jacke",
                "Mantel",
                "Kleid",
            },
        ),
    ):
        if feature in features:
            items.intersection_update(selection)
    return items or group or MODE_ITEMS


def style_title(title, description):
    # Übernehme nur ausdrücklich ausgewiesene Varianten aus dem Webprospekt.
    # Allgemeine Werbetexte können sich auf andere Artikel beziehen.
    details = []
    for field in re.finditer(
        r"\b(?:farb(?:e|en)|obermaterial|material|schnitt|passform)\s*:\s*([^;.,\n|<>:]{1,60})(?=[;.,\n|<>]|$)",
        description,
        re.I,
    ):
        value = field[1].strip()
        if (
            style_parts(value)[1]
            and value not in details
            and not has(normal(title), normal(value))
        ):
            details.append(value)
    return " · ".join([title, *details[:4]])


@lru_cache(maxsize=4096)
def nf_item(text):
    key = style_parts(text)[0]
    if has(key, "eau de parfum") or has(key, "edp"):
        return "Eau de Parfum"
    if has(key, "eau de toilette") or has(key, "edt"):
        return "Eau de Toilette"
    for match in NF_PATTERN.finditer(key):
        alias = match[0]
        if (
            alias in ("aa", "aaa")
            and key != alias
            and not re.search(
                r"\b(?:batterien|batterie|alkaline|mignon|micro|aerocell|activ energy|rubin|paradiso|paradies)\b",
                key,
            )
        ):
            continue
        return NF_INDEX[alias]
    if "pair3" in globals() and (p := pair3(text)):
        return p[1]
    return None


@lru_cache(maxsize=2048)
def nf_targets(text):
    return NF_BROAD.get(nf_key(text)) or (
        {k} if (k := nf_item(text)) else style_groups(text)
    )


def mode_targets(text):
    """Erkannte Kleidung und Schuhe haben Vorrang vor den Alltagsartikeln."""
    items = nf_targets(text)
    return items if items <= MODE_ITEMS else frozenset()


@lru_cache(maxsize=2048)
def sports_search(query):
    items = mode_targets(query)
    return (
        bool(items)
        and items <= SPORTS_RANGE
        and not (
            style_parts(query)[1] & {"rollkragen", "strick", "wolle"}
            and not items <= FOOTWEAR
        )
    )


def mode_prices(item, query=None):
    # Discounter nur bei einem tatsächlichen Angebot berücksichtigen.
    return {
        chain: cents
        for chain, cents in STANDARD_PREISE[item]["cent"].items()
        if chain in FASHION_RULES
        and (chain not in SNEAKER_SHOPS or query is None or sports_search(query))
    }


@lru_cache(maxsize=2048)
def nf_brands_in(key):
    return tuple(normal(brand) for brand in NF_NAMES if has(key, normal(brand)))


def beauty_match(q, name):
    wanted = nf_targets(q)
    item = nf_item(name)
    if item not in BEAUTY:
        return False
    if nf_key(q) in BEAUTY_GROUPS:
        return item in wanted
    key = normal(name)
    query = normal(q)
    if (p := pair3(q)) and p != pair3(name):
        return False
    for brand in (
        "dior",
        "chanel",
        "armani",
        "nivea",
        "balea",
        "isana",
        "aveo",
        "alverde",
        "alterra",
        "denkmit",
        "domol",
        "hugo boss",
        "calvin klein",
        "lancome",
        "gucci",
        "prada",
        "versace",
        "pampers",
        "ariel",
        "persil",
    ):
        if has(query, brand) and not has(key, brand):
            return False
    if BEAUTY[item] == "duft":
        for pattern in (
            r"\b(?:damen|frau|women|femme|damenduft|damenparfuem|damenparfum)\b",
            r"\b(?:herren|mann|men|homme|herrenduft|herrenparfuem|herrenparfum)\b",
        ):
            if re.search(pattern, query) and not re.search(pattern, key):
                return False
    if "Parfüm" in wanted:
        return BEAUTY[item] == "duft"
    if wanted & {"Damenduft", "Herrenduft"}:
        target = next(iter(wanted))
        gender = (
            r"\b(?:herren|mann|men|homme|herrenduft|herrenparfuem|herrenparfum)\b"
            if target == "Herrenduft"
            else r"\b(?:damen|frau|women|femme|damenduft|damenparfuem|damenparfum)\b"
        )
        return BEAUTY[item] == "duft" and bool(re.search(gender, key))
    return item in wanted


def nf_match(query, product, category_text=""):
    if (items := nf_targets(query)) and items <= BEAUTY.keys():
        return beauty_match(query, product)
    wanted = nf_targets(query)
    if not wanted:
        return None
    key = nf_key(query)
    title = nf_key(product)
    for brand in nf_brands_in(key):
        if not has(title, brand):
            return False
    if key in ("non food", "nonfood") and (
        nf_brands_in(title) or has(title, "batterien")
    ):
        return True
    if key == "batterien" and has(title, "batterien"):
        return True
    found = nf_item(product)
    if found in MODE_ITEMS and wanted & MODE_ITEMS:
        return any(found in MODE_RELATED.get(k, {k}) for k in wanted) and style_matches(
            query, product
        )
    if found in wanted:
        return True
    if key in (
        "technik",
        "elektronik",
        "non food",
        "nonfood",
        "textilien",
        "reinigung",
        "haushalt",
        "kueche",
        "werkzeug",
    ):
        tags = normal(product + " " + (category_text or ""))
        if has(tags, key):
            return True
        if key in ("technik", "elektronik", "non food", "nonfood"):
            return bool(
                re.search(
                    r"\b(?:technik|elektronik|smartphone|tablet|fernseher|notebook|laptop|smartwatch|smart tv|computer|ambiano|medion|silver ?crest|switch ?on|grundig)\b",
                    tags,
                )
            )
    return False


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


def tea_prices(db, requested, packs, start, today, active):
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
            with st.container(key=f"panel_tea_{hash(title)}"):
                st.html(
                    f'<div class="pr-card"><div class="pr-row"><span class="pr-type">Lieferpreis</span>{shop_badge(chain)}</div><div class="pr-row"><b class="pr-product">{escape(title)}</b><strong>{euro(cent)}</strong></div></div>'
                )
                st.caption(f"{chain} · {street}, {plz} Köln · {dist:.1f} km Luftlinie")
                st.caption(
                    f"{cent / count:.2f} ct/Beutel".replace(".", ",")
                    + f" · {euro(cent * 1000 / grams)}/kg · {age}[Wolt · {when:%d.%m.%Y}]({TEA_SITE + path})"
                )
                tea_routes(start, y, x)
                st.html(uber_button(chain, street, y, x))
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
        detail = (
            euro(cent) + "/l"
            if k == "Eistee"
            else f"{cent / 25:.2f} ct/Beutel".replace(".", ",")
        )
        if (k, c, b) in TEA_WEIGHTS:
            detail += " · " + fresh_rate(cent, TEA_WEIGHTS[k, c, b][0]) + "/kg"
        reference_card(
            k, b, c, euro(cent), size, target, dist, source, stamp, start, detail
        )
        if k not in active:
            standard_cards(
                start,
                k,
                size,
                {chain: price for price, _, chain, *_ in reversed(options)},
            )
        with st.expander(f"{k} · {len(options)} Ketten vergleichen"):
            for price, d, chain, brand, ziel, src, day in options:
                st.write(f"**{chain} · {brand} · ca. {euro(price)}**")
                st.caption(
                    f"{shop_street(chain, ziel[0], *ziel[2:])}, {ziel[1]} · {d:.1f} km Luftlinie"
                )
                detail = f"{price / 25:.2f} ct/Beutel".replace(".", ",")
                if k == "Eistee":
                    detail = f"{euro(price)}/l"
                if (k, chain, brand) in TEA_WEIGHTS:
                    grams, url = TEA_WEIGHTS[k, chain, brand]
                    detail += (
                        f" · {euro(price * 1000 / grams)}/kg · [Packungsgröße]({url})"
                    )
                st.caption(f"{detail} · {src} {day or ''}")
                st.html(uber_button(chain, ziel[0], *ziel[2:]))


def tea_routes(start, lat, lon):
    zielpunkt = dict(lat=lat, lon=lon)
    st.html(f"""<div class="wege"><a href="{route(start, zielpunkt, "transit")}" target="_blank" rel="noopener noreferrer">🚆 Bus &amp; Bahn</a>
    <a href="{route(start, zielpunkt, "walking")}" target="_blank" rel="noopener noreferrer">📍 Fuß / Auto</a></div>""")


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
        with st.container(key=f"panel_fallback_{hash(query)}"):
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


# Gruppe | Produkt und Aliase | SB-Gramm | Packung in Cent | Theke je 100 g in Cent
# Modellwerte, keine Meldung über Bestand oder Bedienung vor Ort.
FRISCH = """0|Rinderhackfleisch,Rinderhack,Rind Hackfleisch,Rinder Hackfleisch,Rinder Hack,Hackfleisch vom Rind,Rindermett|500|599|149
0|Schweinehackfleisch,Schweinehack,Schweine Hackfleisch,Schweine Hack,Hackfleisch vom Schwein|500|399|99
0|Gemischtes Hackfleisch,Hackfleisch gemischt,Hackfleisch halb und halb,Hack gemischt,Gemischtes Hack,Hackfleisch,Hack|500|499|119
0|Hähnchenbrustfilet,Hähnchenbrust,Hähnchenbrustfilets,Hähnchen Brustfilet,Hähnchen Brust,Hühnerbrustfilet,Hähnchenfilet|600|649|139
0|Hähnchen,Huhn,Grillhähnchen|1200|599|69
0|Putenbrustfilet,Putenbrust,Putenbrustfilets,Puten Brustfilet,Pute,Putenschnitzel|500|549|139
0|Schweineschnitzel,Schnitzel,Schweine Schnitzel,Schnitzel vom Schwein|500|449|109
0|Schweinefilet,Schweine Filet,Schweinelende|500|599|159
0|Rumpsteak,Rindersteak,Rinder Steak,Rindersteaks,Rumpsteaks,Rinder Rumpsteak,Rump Steak|250|699|349
0|Rinderfilet,Rinderfiletsteak|200|899|549
0|Schweinebraten,Schweinerollbraten|1000|799|99
0|Bratwurst,Bratwürste,Rostbratwurst,Grillbratwurst|400|349|109
0|Wiener Würstchen,Wiener Würstel,Wiener Würste,Wiener Wurst,Wienerwürstchen,Wiener Wuerstchen|400|399|139
0|Leberkäse,Fleischkäse,Leberkäs,Fleischkäs|400|349|109
0|Salami,Salamiaufschnitt,Salami Aufschnitt|100|139|199
0|Kochschinken,Gekochter Schinken,Hinterschinken,Schinken|200|229|169
0|Mortadella,Mortadella Aufschnitt|150|149|139
0|Lyoner,Fleischwurst,Lyoner Aufschnitt|150|139|129
0|Ente,Enten|2000|1398|0
0|Gans,Weihnachtsgans,Gänsebraten,Gänsekeule|4000|3996|0
1|Gouda jung,Junger Gouda,Gouda jung in Scheiben,Gouda,Scheibenkäse,Schnittkäse,Goudascheiben|400|319|109
1|Gouda mittelalt,Mittelalter Gouda,Gouda mittel alt|300|299|139
1|Edamer,Edamer Käse|400|319|109
1|Emmentaler,Emmentaler Käse|250|249|149
1|Tilsiter,Tilsiter Käse|250|219|119
1|Butterkäse,Butter Käse|200|199|139
1|Bergkäse,Berg Käse,Alpenbergkäse|200|299|199
1|Camembert,Weichkäse Camembert|125|129|169
1|Brie,Briekäse|200|199|149
1|Feta,Fetakäse,Schafskäse|200|249|169
1|Hirtenkäse,Salatkäse,Hirten Käse|250|199|119
1|Mozzarella,Mozzarellakugel|125|89|129
1|Parmesan,Parmigiano Reggiano,Parmigiano|200|499|299
1|Grana Padano,Granapadano|200|379|249
1|Frischkäse,Frisch Käse,Doppelrahmfrischkäse|200|119|119
1|Reibekäse,Gratinkäse,Pizzakäse,Geriebener Käse,Käse gerieben|250|199|0
2|Lachsfilet,Frischlachs,Frischer Lachs,Lachs,Lachsfilets,Lachs Filet,Wildlachsfilet|250|599|299
2|Räucherlachs,Räucher Lachs,Lachs geräuchert,Geräucherter Lachs|100|299|399
2|Seelachsfilet,Seelachs,Alaska Seelachs,Alaska Seelachsfilet,Alaskaseelachsfilet,Alaskaseelachs,Seelachs Filet,Alaska Seelachs Filet,Seelachsfilets,Alaska Seelachsfilets|400|399|149
2|Kabeljaufilet,Kabeljau,Kabeljau Filet,Dorsch,Dorschfilet|250|499|259
2|Forelle,Regenbogenforelle,Regenbogen Forelle,Forellen,Regenbogenforellen|500|649|159
2|Dorade,Doraden,Goldbrasse|400|599|189
2|Scholle,Schollenfilet,Schollenfilets|400|599|219
2|Garnelen,Garnele,Shrimps,Prawns|225|399|249
2|Riesengarnelen,Scampi,King Prawns,Riesen Garnelen|250|599|299
2|Matjes,Matjesfilet,Matjesfilets|250|279|169
2|Heringsfilet,Heringsfilets,Hering|200|199|139
2|Thunfischfilet,Thunfisch,Thunfischsteak,Thunfisch Steak,Thunfisch Filet|200|599|369
2|Fischstäbchen,Fisch Stäbchen|450|279|0"""

BEREICHE = ("Fleischtheke", "Käsetheke", "Fischabteilung")
SB = ("SB-Fleisch und Wurst", "SB-Käse", "SB-Fisch")
FR = {}
FA = {}
for line in FRISCH.splitlines():
    dept, names, g, p, t = line.split("|")
    title, *aliases = names.split(",")
    FR[title] = int(dept), int(g), int(p), int(t)
    for alias in [title, *aliases]:
        FA[normal(alias)] = title
    PRODUCTS.setdefault(title, (DEPTS[1 if dept == "1" else 2], "kg", set()))

FG = {}
for ix, terms in enumerate(
    (
        "Fleisch,Fleischtheke,Frischfleisch",
        "Käse,Käsetheke,Kaese",
        "Fisch,Fischtheke,Fischabteilung,Frischfisch,Frischfischtheke",
    )
):
    for term in terms.split(","):
        FG[normal(term)] = {k for k, v in FR.items() if v[0] == ix}
for terms, items in [
    (
        "Hack,Hackfleisch",
        ["Rinderhackfleisch", "Schweinehackfleisch", "Gemischtes Hackfleisch"],
    ),
    ("Aufschnitt,Wurstaufschnitt", ["Salami", "Kochschinken", "Mortadella", "Lyoner"]),
    ("Hähnchen,Huhn", ["Hähnchen", "Hähnchenbrustfilet"]),
    ("Gouda,Scheibenkäse", ["Gouda jung", "Gouda mittelalt"]),
    ("Lachs", ["Lachsfilet", "Räucherlachs"]),
    ("Garnelen", ["Garnelen", "Riesengarnelen"]),
    ("Feta,Hirtenkäse", ["Feta", "Hirtenkäse"]),
    ("Parmesan,Grana Padano", ["Parmesan", "Grana Padano"]),
]:
    for term in terms.split(","):
        FG[normal(term)] = set(items)
FRE = re.compile(
    r"\b(?:" + "|".join(map(re.escape, sorted(FA, key=len, reverse=True))) + r")\b"
)


@lru_cache(maxsize=4096)
def frisch_id(name):
    s = normal(name)
    if has(s, "schweineschnitzel") and has(s, "wiener art"):
        return "Schweineschnitzel"
    if re.search(
        r"\b(?:pizza|suppe|salat|chips|sauce|sosse|sandwich|katzenfutter|hundefutter|vegan\w*|vegetarisch\w*|wiener schnitzel|wiener art)\b",
        s,
    ):
        return None
    if has(s, "thunfisch") and re.search(
        r"\b(?:dose|konserve|eigenen saft|in oel|sonnenblumenoel|aufguss)\b", s
    ):
        return None
    found = FRE.findall(s)
    if found:
        return FA[max(found, key=len)]


def fresh_targets(q):
    key = normal(q)
    if key in FG:
        return FG[key]
    return {FA[key]} if key in FA else set()


def fresh_seed():
    # SB-Preisstaffeln in Cent pro Packung. Keine Preiszusage für einzelne Filialen.
    for k, (dept, g, p, t) in FR.items():
        for chain, brand, tier in [
            ("REWE", "ja!", 1),
            ("EDEKA", "Gut & Günstig", 1),
            ("ALDI NORD", "ALDI Nord", 0),
            ("ALDI SÜD", "ALDI Süd", 0),
            ("Lidl", "Lidl", 0),
            ("Netto", "Netto", 0),
            ("Penny", "Penny", 0),
            ("Kaufland", "K-Classic", 0),
        ]:
            label = "TK-Fisch" if k == "Fischstäbchen" else SB[dept]
            if chain == "Lidl":
                brand = ("Metzgerfrisch", "Milbona", "Ocean Sea")[dept]
            if chain.startswith("ALDI "):
                brand = ("Meine Metzgerei", "Milsani", "Almare")[dept]
            yield k, chain, label, brand, g, p + tier * (10 if p < 400 else 20)
            if t and chain in ("REWE", "EDEKA", "Kaufland"):
                yield (
                    k,
                    chain,
                    ("Fleischtheke", "Käsetheke", "Frischfischtheke")[dept],
                    "",
                    100,
                    t,
                )


def fresh_local(db, shops):
    result = {}
    for k, c, kind, brand, g, cents in db.execute(
        "SELECT produkt,kette,art,marke,gramm,cent FROM frische_referenz"
    ):
        if k not in FR or c not in shops:
            continue
        d, z = shops[c]
        if d <= RADIUS:
            result.setdefault(k, []).append(
                (cents * 1000 / g, d, c, kind, brand, g, cents, z)
            )
    for options in result.values():
        options.sort()
    return result


def fresh_rate(cents, grams):
    # Halbe Cent kaufmännisch aufrunden (3,99 € für 400 g ergeben 9,98 €/kg).
    from decimal import Decimal, ROUND_HALF_UP

    value = Decimal(cents) * 1000 / Decimal(str(grams))
    return euro(int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)))


def rate_label(a):
    if frisch_id(a["produkt"]):
        q = basis(a["menge"])
        if q and q[1] == "kg":
            return fresh_rate(a["preis_cent"], round(q[0] * 1000, 8))
    return euro(a["grund"] * 100)


def fresh_line(row):
    kg, d, c, kind, b, g, p, z = row
    label = kind + (" · Eigenmarke " + b if b else "") + " · Richtwert"
    st.html(f"""<div class="pr-card"><div class="pr-row">{shop_badge(c)}<small>{escape(label)}</small></div>
    <div class="pr-row"><b>{g} g</b><strong>{euro(p)}</strong></div>
    <small>{fresh_rate(p, g)}/kg</small>
    <small>📍 {escape(shop_street(c, z[0], *z[2:]))}, {escape(z[1])} · {d:.1f} km</small></div>""")


def fresh_cards(requested, local, offers, start):
    if not requested:
        return
    st.subheader("Frische im Umkreis")
    st.caption(
        "Bundesweite Modellpreise für typische Packungen und 100 g an der Theke. Die Adresse zeigt die nächste Filiale der Kette. Sortiment, Bedienungstheke und Preis sind dort nicht bestätigt. Richtwerte zählen nicht zur Summe."
    )
    active = {
        frisch_id(a["produkt"])
        for a, _ in offers
        if a["art"] not in ("Beispiel", "Bestand")
    }
    for k in sorted(FR, key=lambda k: k not in active):
        if k not in requested:
            continue
        options = local.get(k, [])
        actual = [
            (a, d)
            for a, d in offers
            if a["art"] not in ("Beispiel", "Bestand") and frisch_id(a["produkt"]) == k
        ]
        with st.container(key="panel_fr_" + normal(k).replace(" ", "_")):
            st.html(f'<div class="pr-title">{escape(k)}</div>')
            for a, d in sorted(actual, key=lambda pair: pair[0]["grund"] or math.inf):
                rate = (
                    f" · {rate_label(a)}/kg"
                    if a["grund"] and PRODUCTS[a["gruppe"]][1] == "kg"
                    else ""
                )
                st.write(
                    f"{a['art']} · {a['markt']} · {euro(a['preis_cent'])} / {a['menge']}{rate}"
                )
                st.caption(
                    f"{a['produkt']} · {shop_street(a['markt'], a['strasse'], a['lat'], a['lon'])}, {a['plz']} · {d:.1f} km · {a['hinweis']}"
                )
                st.html(uber_offer(a))
            if not options:
                st.caption("Keine passende Filiale mit Richtwert im Umkreis.")
                continue
            for sb in (True, False):
                best = next((r for r in options if bool(r[4]) == sb), None)
                if best:
                    fresh_line(best)
                    st.html(uber_button(best[2], best[-1][0], *best[-1][2:]))
            if not any(a["art"] in (WOCHE, AKTION, "Kurzaktion") for a, _ in actual):
                for kind, grams in sorted({(r[3], r[5]) for r in options}):
                    prices = {
                        r[2]: r[6]
                        for r in reversed(options)
                        if (r[3], r[5]) == (kind, grams)
                    }
                    standard_cards(
                        start, f"{k} · {kind} · {grams} g", f"{grams} g", prices
                    )
            with st.expander(
                "Alle Richtwerte und Routen",
                key="fresh_more_" + normal(k),
                on_change="rerun",
            ) as more:
                if not more.open:
                    continue
                for r in options:
                    fresh_line(r)
                    tea_routes(start, *r[-1][2:])
                    st.html(uber_button(r[2], r[-1][0], *r[-1][2:]))


# Vorrat: Packungsgröße und Modellpreise in Cent je Vertriebskanal.
# Supermarkt / Discounter / Drogerie / Biomarkt. "-" = kein Vergleich.
# Die Werte sind pflegbar über koeln_referenz. Keine Bestandsangaben.
PANTRY_DATA = {
    "Saaten": """Sesam,Sesamsaat,Sesamsamen,Sesamkörner,Sesam Saat,Sesam Samen|250 g|199 179 219 249
Gerösteter Sesam,Röstsesam,Sesam geröstet|100 g|179 149 199 229
Leinsamen,Leinsaat,Lein Samen,Flachssamen|500 g|199 169 219 249
Chiasamen,Chia,Chia Samen,Chia Saat|200 g|249 199 249 299
Sonnenblumenkerne,Sonnenblumenkern,Sonnenblumen Kerne|500 g|249 199 249 299
Kürbiskerne,Kürbiskern,Kürbis Kerne|200 g|279 249 299 349
Hanfsamen,Hanfsaat,Hanf Samen|150 g|349 299 369 399
Blaumohn,Backmohn,Mohn,Mohnsamen|250 g|249 219 269 299
Flohsamenschalen,Flohsamen Schalen|200 g|499 449 495 599
Pinienkerne,Pinienkern,Pinien Kerne|50 g|299 269 325 379""",
    "Nüsse": """Mandeln,Mandelkerne,Mandelkern,Mandel,Mandel Kerne|200 g|299 269 345 399
Walnüsse,Walnuss,Walnusskerne,Walnusskern,Walnuss Kerne|200 g|299 269 349 399
Haselnüsse,Haselnuss,Haselnusskerne,Haselnuss Kerne|200 g|329 299 399 449
Cashewkerne,Cashews,Cashew,Cashewnüsse,Cashew Kerne|200 g|299 249 345 399
Pistazien,Pistazie|250 g|449 399 549 599
Pekannüsse,Pekannuss,Pekannusskerne|100 g|299 249 349 399
Paranüsse,Paranuss,Paranusskerne|150 g|349 299 399 449
Nussmix,Nussmischung,Nuss Mix|200 g|299 249 349 399
Studentenfutter|200 g|229 199 269 299""",
    "Gewürze": """Zimt,Zimtpulver,Ceylon Zimt,Cassia Zimt|40 g|129 99 179 229
Zimtstangen,Zimtstange,Zimt Stangen|20 g|179 149 199 249
Kurkuma,Kurkumapulver,Kurkuma Pulver,Curcuma,Turmeric,Gelbwurz|50 g|149 119 189 229
Paprikapulver,Paprika Pulver,Paprikagewürz,Paprika edelsüß,Paprika rosenscharf,Edelsüß Paprika|50 g|129 99 169 219
Kreuzkümmel,Kreuz Kümmel,Cumin,Kumin,Kreuzkümmelpulver|40 g|159 129 195 249
Kümmel,Kümmelsamen|40 g|129 99 175 219
Pfeffer,Schwarzer Pfeffer,Pfefferkörner,Pfefferkorn|50 g|179 149 225 269
Curry,Currypulver,Curry Pulver|50 g|129 99 175 229
Chiliflocken,Chili Flocken,Chilliflocken|30 g|149 119 195 249
Chilipulver,Chili Pulver,Cayennepfeffer,Cayenne Pfeffer|40 g|149 119 195 249
Knoblauchpulver,Knoblauchgranulat,Knoblauch Pulver|60 g|149 129 195 249
Ingwerpulver,Ingwer Pulver|40 g|159 129 195 249
Muskatnuss,Muskat,Muskatnüsse,Muskatpulver|15 g|199 169 249 299
Oregano|15 g|129 99 169 219
Thymian|20 g|129 99 169 219
Basilikum|15 g|129 99 169 219
Rosmarin|25 g|129 99 169 219
Koriandersamen,Koriandersaat,Koriander Samen|35 g|159 129 199 249
Lorbeerblätter,Lorbeerblatt|5 g|119 99 159 199
Gewürznelken,Gewürznelke,Nelken|20 g|179 149 219 279""",
    "Backzutaten": """Backpulver,Back Pulver|6 x 15 g|69 59 119 149
Weinsteinbackpulver,Weinstein Backpulver|3 x 17 g|129 99 125 149
Vanillezucker,Vanille Zucker,Bourbon Vanillezucker|3 x 8 g|159 129 165 199
Vanillinzucker,Vanillin Zucker|10 x 8 g|79 69 99 119
Hefe,Frischhefe,Backhefe,frische Hefe,Hefewürfel|42 g|19 15 - 49
Trockenhefe,Trocken Hefe,Trockenbackhefe|3 x 7 g|89 79 125 149
Natron,Speisenatron,Backnatron,Kaisernatron|50 g|79 69 95 129
Speisestärke,Maisstärke,Mais Stärke,Speise Stärke|400 g|139 119 195 249
Puderzucker,Puder Zucker,Staubzucker|250 g|69 59 99 149
Rohrzucker,Rohrohrzucker|500 g|189 169 195 249
Backkakao,Kakao zum Backen,Back Kakao|250 g|399 349 449 499
Kuvertüre,Schokoladenkuvertüre,Blockschokolade|200 g|249 199 299 349
Schokotropfen,Schokoladentropfen,Schoko Drops|100 g|179 149 219 249
Kokosraspeln,Kokosflocken,Kokos Raspeln|200 g|169 149 199 249
Rosinen,Sultaninen,Rosine|250 g|179 149 199 249
Sahnesteif,Sahnefest,Sahne Steif|5 x 8 g|89 79 119 149
Gelierzucker,Gelier Zucker|500 g|139 119 179 199
Dinkelmehl,Dinkel Mehl|1 kg|179 149 195 229
Roggenmehl,Roggen Mehl|1 kg|139 119 179 199
Mandelmehl,Mandel Mehl|200 g|499 449 495 599""",
    "Vorratsartikel": """Kichererbsen,Kichererbse|400 g|99 89 119 149
Couscous,Cous Cous|500 g|179 149 195 249
Bulgur|500 g|179 149 195 249
Quinoa|500 g|349 299 375 449
Hirse,Goldhirse|500 g|199 179 225 269
Grieß,Weichweizengrieß,Hartweizengrieß,Weizengrieß|500 g|99 89 145 179
Paniermehl,Semmelbrösel|400 g|119 99 159 199
Tomatenmark,Tomaten Mark|200 g|129 109 155 179
Passierte Tomaten,Tomaten passiert,Passata|500 g|99 89 129 159
Kokosmilch,Kokos Milch|400 ml|179 149 195 229
Gemüsebrühe,Brühpulver,Gemüse Brühe|150 g|149 129 195 249
Sojasauce,Sojasoße,Soja Sauce|250 ml|199 169 265 349
Apfelessig,Apfel Essig|500 ml|159 129 195 249
Sesamöl,Sesam Öl|250 ml|399 349 445 499
Tahin,Tahini,Sesammus,Sesampaste,Sesam Mus,Sesam Paste|250 g|349 299 345 399
Erdnussmus,Erdnuss Mus|250 g|249 199 265 299
Mandelmus,Mandel Mus|250 g|599 499 575 699
Datteln,Dattel|200 g|199 179 245 299""",
}
FOOD_CHANNELS = (
    CHANNELS[0] + ("tegut",),
    CHANNELS[1],
    CHANNELS[2],
    ("Alnatura", "Denns"),
)
PANTRY = {}
PANTRY_ALIASES = {}
PANTRY_GROUPS = {}
for group, lines in PANTRY_DATA.items():
    members = set()
    for line in lines.splitlines():
        terms, size, values = line.split("|")
        item = terms.split(",")[0]
        members.add(item)
        PANTRY[item] = group
        for term in terms.split(","):
            PANTRY_ALIASES[normal(term)] = item
        # Eigener Wortgrenzen-Index statt unspezifischer Teilwortsuche.
        PRODUCTS[item] = (DEPTS[4], "l" if size.endswith("ml") else "kg", set())
        prices = {
            chain: int(v)
            for v, chains in zip(values.split(), FOOD_CHANNELS)
            if v != "-"
            for chain in chains
        }
        STANDARD_PREISE[item] = dict(menge=size, cent=prices)
    PANTRY_GROUPS[normal(group)] = members
for alias, parent in {
    "gewuerz": "gewuerze",
    "saat": "saaten",
    "samen": "saaten",
    "kerne": "saaten",
    "nuss": "nuesse",
    "backzutat": "backzutaten",
    "backen": "backzutaten",
    "samen und kerne": "saaten",
}.items():
    PANTRY_GROUPS[alias] = PANTRY_GROUPS[parent]


def register_pantry():
    # Dieselben Gebinde für Prospektvergleich und lokale Richtpreise.
    for title in PANTRY:
        entry = STANDARD_PREISE[title]
        SIZES[title] = (entry["menge"], "")
        quantity, unit = basis(entry["menge"])
        for chain, cent in entry["cent"].items():
            SEED.append(
                (title, chain, "Kategorievergleich", unit, cent / 100 / quantity)
            )


# Flexion nur für explizite Merkmale. Ein unbekanntes Substantiv bleibt erhalten.
ATTR_FORMS = {
    "bio": r"bio|biologisch|oekologisch|oeko",
    "geröstet": r"geroestet|roestfrisch",
    "ungeröstet": r"ungeroestet",
    "gemahlen": r"gemahlen|vermahlen",
    "ungemahlen": r"ungemahlen",
    "ungeschält": r"ungeschaelt",
    "geschält": r"geschaelt",
    "geschrotet": r"geschrotet",
    "gehackt": r"gehackt",
    "gehobelt": r"gehobelt|geblaettert",
    "getrocknet": r"getrocknet",
    "gesalzen": r"gesalzen",
    "ungesalzen": r"ungesalzen",
    "geräuchert": r"geraeuchert",
    "naturbelassen": r"naturbelassen",
    "ganz": r"ganz",
    "fein": r"fein",
    "grob": r"grob",
    "schwarz": r"schwarz",
    "weiß": r"weiss",
    "edelsüß": r"edelsuess",
    "rosenscharf": r"rosenscharf",
}
ATTR_INDEX = {
    stem + ending: feature
    for feature, stems in ATTR_FORMS.items()
    for stem in stems.split("|")
    for ending in (
        ("",) if stem in {"bio", "oeko"} else ("", "e", "en", "em", "es", "er")
    )
}
PANTRY_INDEX = re.compile(
    r"\b(?:"
    + "|".join(map(re.escape, sorted(PANTRY_ALIASES, key=len, reverse=True)))
    + r")\b"
)
# Verhindert z. B. Sesambrötchen, Zimt-Tee und Schokolade mit Mandeln.
OTHER_FOOD = re.compile(
    r"\b(?:brot|broetchen|bagel|knaeckebrot|cracker|stangen|kekse?|riegel|schokolade|schoko|muesli|joghurt|milch|drink|tee|kaffee|saft|bier|chips|eis|kuchen|pralinen|aufstrich|baguette|pizza|suppe|tofu|nudeln|pesto|shampoo|seife|duschgel|creme|kapseln|tabletten|bonbons?|bonbon|granola|waffeln?|gebaeck|likoer|parfuem|schnecken?|pudding|sauce|sosse|oel|butter|kaese|wurst|bratwurst)\b"
)


@lru_cache(maxsize=4096)
def food_words(text):
    key = normal(MENGE.sub(" ", text))
    key = re.sub(r"\b(?:dmbio|enerbio|rewe bio|bioland|naturland|oeko)\b", "bio", key)
    key = re.sub(
        r"\bbio(?=(?:sesam|chia|lein|sonnenblumen|kuerbis|mandel|walnuss|walnuesse|zimt|kurkuma|paprika|kreuzkuemmel|hefe|milch|zitrone|mehl|eier|hafer|hanf|reis|nuess)\w*\b)",
        "bio ",
        key,
    )
    key = re.sub(r"\b(?:nicht geroestet|ohne roestung)\b", "ungeroestet", key)
    key = re.sub(r"\b(?:nicht geschaelt|mit schale)\b", "ungeschaelt", key)
    key = re.sub(r"\b(?:nicht gesalzen|ohne salz)\b", "ungesalzen", key)
    key = re.sub(r"\b(?:nicht gemahlen|ganze koerner)\b", "ungemahlen", key)
    key = re.sub(r"\b(?:geroestet|roest)sesam\b", "geroestet sesam", key)
    key = re.sub(r"\b(?:gem|gemahl)\b", "gemahlen", key)
    words = key.split()
    attrs = frozenset(ATTR_INDEX[w] for w in words if w in ATTR_INDEX)
    core = " ".join(
        w
        for i, w in enumerate(words)
        if w not in ATTR_INDEX
        and not (
            w == "und"
            and 0 < i < len(words) - 1
            and words[i - 1] in ATTR_INDEX
            and words[i + 1] in ATTR_INDEX
        )
    )
    return key, core, attrs


def variant(item, attrs):
    if item == "Sesam" and "geröstet" in attrs:
        return "Gerösteter Sesam"
    return item


@lru_cache(maxsize=4096)
def pantry_product(text):
    key, core, attrs = food_words(text)
    for words in (key, core):
        if words in PANTRY_ALIASES:
            return variant(PANTRY_ALIASES[words], attrs)
    for words in (key, core):
        match = PANTRY_INDEX.search(words)
        if not match:
            continue
        rest = words[: match.start()] + " " + words[match.end() :]
        if OTHER_FOOD.search(rest) or has(rest, "mit") or PANTRY_INDEX.search(rest):
            continue
        if re.search(
            r"\b(?:frische?|frischer|frisches|topf|pflanze|bund)\b", rest
        ) and match[0] in ("basilikum", "rosmarin", "thymian", "oregano", "kurkuma"):
            continue
        return variant(PANTRY_ALIASES[match[0]], attrs)


@lru_cache(maxsize=2048)
def pantry_targets(text):
    key, core, attrs = food_words(text)
    if core in PANTRY_GROUPS:
        return frozenset(PANTRY_GROUPS[core])
    item = PANTRY_ALIASES.get(key) or PANTRY_ALIASES.get(core)
    if item:
        return frozenset([variant(item, attrs)])
    return frozenset()


def pantry_match(query, name, amount=""):
    if mode_targets(query):
        return None
    wanted = pantry_targets(query)
    key, core, attrs = food_words(query)
    if not wanted and (not attrs or key in DG):
        return None
    product, base, found = food_words(name)
    if not attrs <= found:
        return False
    if (size := basis(query)) and size != (basis(amount) or basis(name)):
        return False
    if wanted:
        item = category(name)
        if item == "Gerösteter Sesam" and "Sesam" in wanted:
            item = "Sesam"
        if item not in wanted:
            return False
        for word in ("ceylon", "cassia", "bourbon"):
            if has(key, word) and not has(product, word):
                return False
        return True
    if not core:
        return False
    if core == "milch":
        return category(name) == "Milch"
    if not all(has(base, word) for word in core.split()):
        # Andere Kataloge dürfen weiterhin ihre eigenen Synonyme anwenden.
        return None
    return True


@lru_cache(maxsize=8192)
def category(text):
    if item := nf_item(text):
        return item
    if martini_name(text):
        return "Martini"
    drink = beverage(drinkkey(text))
    if drink and not (drink == "Kakaopulver" and pantry_product(text) == "Backkakao"):
        return drink
    if item := pantry_product(text):
        return item
    s = norm(text)
    if normal(text) in (
        "bio zitronen",
        "bio zitrone",
        "bio zitronennetz",
        "biozitronen",
        "biozitrone",
    ):
        return "Bio-Zitronen"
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
    if item := frisch_id(text):
        return item
    return {
        "milka": "Schokolade",
        "chiquita": "Bananen",
        "barilla": "Nudeln",
        "cola": "Cola",
    }.get(s)


def targets(q):
    if items := mode_targets(q):
        return items
    if items := pantry_targets(q):
        return set(items)
    if normal(q) == "vorrat":
        return set(GROUPS["vorrat"].split()) | set(PANTRY)
    if items := nf_targets(q):
        return items
    if items := fresh_targets(q):
        return items
    drinks = drink_targets(q)
    if drinks:
        return drinks
    s = norm(q)
    for k in GROUPS:
        if normal(k) == normal(s):
            s = k
    return set(GROUPS[s].split()) if s in GROUPS else {category(s)} - {None}


def matches(q, name, k):
    if mode_targets(q):
        return nf_match(q, name)
    if (answer := pantry_match(q, name)) is not None:
        return answer
    if k in PANTRY and normal(q) in (
        "paprika",
        "tomaten",
        "milch",
        "zucker",
        "mehl",
        "mais",
        "mandel",
        "kaese",
    ):
        return False
    if items := fresh_targets(q):
        item = frisch_id(name)
        if item:
            return item in items
        if normal(q) in ("fisch", "thunfisch") and k == "Thunfisch":
            return True
        if k == "Käse" and normal(q) in ("kaese", "kaesetheke"):
            return True
        return False
    if k in PRODUCE and normal(q) in {normal(w) for w in PRODUCTS[k][2]}:
        return True
    if k == "Bio-Zitronen" and normal(q) in {
        normal(w) for w in PRODUCTS["Zitronen"][2]
    }:
        return True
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
    return 47.20 <= y <= 55.1 and 5.85 <= x <= 15.06


@st.cache_resource
def resources():
    return ThreadPoolExecutor(2), Lock(), {}, [0.0], Lock()


def locate(label):
    _, _, _, last, lock = resources()
    args = {"postalcode": label} if re.fullmatch(r"\d{5}", label) else {"q": label}
    results = nominatim("search", dict(countrycodes="de", limit=5, **args), last, lock)
    for row in results:
        a = row.get("address", {})
        pos = float(row["lat"]), float(row["lon"])
        if inside(*pos) and a.get("country_code", "de") == "de":
            return pos, city_of(a) or (
                row.get("name", "")
                if row.get("addresstype") in ("city", "town", "village")
                else ""
            )
    raise ValueError("Keine deutsche Adresse gefunden.")


def nominatim(endpoint, params, last, lock):
    with lock:
        time.sleep(max(0, last[0] + 1.1 - time.monotonic()))
        last[0] = time.monotonic()
        result = requests.get(
            "https://nominatim.openstreetmap.org/" + endpoint,
            params=dict(format="jsonv2", addressdetails=1, **params),
            headers={
                "User-Agent": "Preisradar-DE/2.0 (Streamlit Standortsuche)",
                "Accept-Language": "de",
            },
            timeout=5,
        )
        result.raise_for_status()
        return result.json()


def update(pos):
    query = overpass_query(pos)
    for host in (
        "https://overpass-api.de/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
    ):
        try:
            res = requests.post(
                host,
                data={"data": query},
                headers={"User-Agent": "Preisradar-DE/2.0"},
                timeout=(4, 30),
            )
            res.raise_for_status()
            payload = res.json()
            if payload.get("remark"):
                continue
            rows = [shop for item in payload["elements"] if (shop := store(item))]
            if rows:
                break
        except (
            requests.RequestException,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
        ):
            continue
    else:
        raise ValueError("Keine vollständigen Filialdaten von Overpass")
    with cache_db() as c:
        c.execute(
            "INSERT OR REPLACE INTO koeln_filialen_cache VALUES(?,?,?,?)",
            (*pos, time.time(), json.dumps([(*r, "shops_v5") for r in rows])),
        )


@st.cache_resource
def offline_extra():
    # OSM / BBBike, ODbL. Ergänzende Filialen aus denselben vier Stadtauszügen.
    rows = json.loads(
        zlib.decompress(
            base64.b64decode(
                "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"
            )
        )
    )

    for row in rows:
        row[1] = display_address(row[1])
    return rows


@st.cache_resource
def offline_mode():
    # OSM / BBBike, ODbL: Köln, Hamburg, Berlin und München.
    data = json.loads(
        zlib.decompress(
            base64.b64decode(
                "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"
            )
        )
    )
    return [
        (sneaker_chain(c or n) or c or n, display_address(a), y / 1e6, x / 1e6, n)
        for y, x, a, n, c in data
    ]


# OSM / BBBike, ODbL. Parfümerien aus den vier vorhandenen Stadtauszügen.
@st.cache_resource
def offline_beauty():
    return json.loads(
        zlib.decompress(
            base64.b64decode(
                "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"
            )
        )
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
    # Alte Suchregeln decken nicht alle Branchen ab. Sofort neu abfragen.
    cached = json.loads(row[1]) if row else []
    if (
        not cached
        or any(len(r) != 6 or r[-1] != "shops_v5" for r in cached)
        or time.time() - row[0] > 86400
    ):
        job_key = ("shops_v5", *cell)
        pool, lock, jobs, _, _ = resources()
        with lock:
            if job_key not in jobs or time.time() - jobs[job_key][0] > 300:
                jobs[job_key] = time.time(), pool.submit(update, cell)
            job = jobs[job_key][1]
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
    by_chain = {}
    backup = (
        [(c, f"{s}, {p} Köln", y, x) for c, s, p, y, x in FILIALEN]
        + FALLBACK
        + offline()[0]
    )
    if not row:
        # Auch ältere benachbarte Kacheln helfen bei einem Ausfall.
        with cache_db() as c:
            caches = c.execute(
                "SELECT daten FROM koeln_filialen_cache WHERE abs(y-?)<0.10 AND abs(x-?)<0.16 ORDER BY stand DESC LIMIT 8",
                cell,
            )
            backup = [item for (data,) in caches for item in json.loads(data)] + backup
    backup = [
        f
        for f in backup
        if abs(f[2] - origin[0]) < 0.05 and abs(f[3] - origin[1]) < 0.081
    ]
    candidates = json.loads(row[1]) if row else backup
    if not row or any(len(r) != 6 or r[-1] != "shops_v5" for r in candidates):
        candidates = candidates + offline_extra() + offline_mode() + offline_beauty()

    # Bei einer Doppelmeldung durch Gebäude und Punkt den konkreten Namen bevorzugen.
    def quality(r):
        return (
            len(r) > 4 and normal(r[4]) != normal(r[0]),
            not missing_street(r[1]),
            len(r[4]) if len(r) > 4 else 0,
        )

    for chain, addr, y, x, *names in sorted(candidates, key=quality, reverse=True):
        name = names[0] if names else chain
        dist = km(origin, (y, x))
        if dist > RADIUS:
            continue
        # Bestehende Filial-Caches ohne erneuten Netzabruf normalisieren.
        chain = sneaker_chain(chain) or chain
        if chain in MARKETS and (
            chain == "ALDI" or missing_street(addr) or not re.search(r", \d{5} .", addr)
        ):
            for k, a, b, l, *_ in backup:
                if (chain == k or (chain == "ALDI" and k.startswith("ALDI "))) and km(
                    (y, x), (b, l)
                ) < 0.08:
                    if name == chain:
                        name = k
                    chain = k
                    if missing_street(addr) and not missing_street(a):
                        addr = a
                    elif addr and not re.search(r", \d{5} .", addr) and ", " in a:
                        addr = addr.partition(", ")[0] + ", " + a.partition(", ")[2]
                    break
        addr = display_address(addr)

        if chain != LOCAL_MODE and any(
            chain == k
            and (normal(name) == normal(other) or name == chain or other == k)
            and (
                (
                    addr == a
                    and not missing_street(addr)
                    and re.search(r"\d", addr.split(",")[0])
                )
                or (
                    km((y, x), (b, l)) < 0.06
                    and (
                        addr == a
                        or missing_street(addr)
                        or missing_street(a)
                        or normal(addr.partition(",")[0]) == normal(a.partition(",")[0])
                    )
                )
            )
            for _, k, a, b, l, other in by_chain.get(chain, ())
        ):
            continue
        selected.append((dist, chain, addr, y, x, name))
        by_chain.setdefault(chain, []).append(selected[-1])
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


def pack_options(db, shops):
    result = {}
    for k, c, b, u, p, source, day in db.execute("SELECT * FROM koeln_referenz"):
        if (
            k not in SIZES
            or k in TEA_KINDS
            or k == "Tee"
            or k not in PRODUCTS
            or PRODUCTS[k][1] != u
        ):
            continue
        if c == "*":
            if not shops:
                continue
            d, z = math.inf, None
        elif c in shops and shops[c][0] <= RADIUS:
            d, z = shops[c]
        else:
            continue
        cents = pack_cents(k, p)
        qty, _ = basis(SIZES[k][0])
        if cents > 0:
            result.setdefault(k, []).append(
                (cents / 100 / qty, c, b, d, z, source, day)
            )
    for k, rows in result.items():
        rows.sort(key=lambda r: (r[1] == "*", r[0], r[3]))
        if rows[0][1] != "*":
            result[k] = [r for r in rows if r[1] != "*"]
    return result


def referenzen(db, auswahl):
    return {k: v[0] for k, v in pack_options(db, auswahl).items()}


def better_ad(a, k, rate):
    return (
        a["gruppe"] == k
        and a["art"] in (WOCHE, AKTION, "Kurzaktion")
        and a["grund"] is not None
        and not a.get("tee_beutel")
        and round(a["grund"], 8) < round(rate, 8)
    )


def tea_cheaper(a, k, choices):
    if (
        not choices
        or a["art"] not in (WOCHE, AKTION, "Kurzaktion")
        or a["grund"] is None
    ):
        return False
    if k == "Eistee":
        return a["preis_cent"] < choices[0][0] * basis(a["menge"])[0] - 1e-8
    if a.get("tee_beutel"):
        return a["preis_cent"] * 25 < choices[0][0] * basis(a["menge"])[0]
    known = [
        price * 10 / TEA_WEIGHTS[k, c, b][0]
        for price, _, c, b, *_ in choices
        if (k, c, b) in TEA_WEIGHTS
    ]
    return bool(known) and round(a["grund"], 8) < round(min(known), 8)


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
            label = (
                "Kategoriepreis" if b == "Kategorievergleich" else "Reguläre Eigenmarke"
            )
            a["warnung"] = (
                f"Achtung: {label} laut Richtwert günstiger · {b} {k} bei {c} für ca. {euro(pack_cents(k, p))} pro {pack_title(k)} ({unit_label(p, q[1])})."
            )


def tipp(k, options, start):
    p, c, b, dist, z, src, day = options[0]
    size = pack_title(k)
    price = euro(pack_cents(k, p))
    if c == "*":
        st.html(
            f'<section class="pr-card"><div class="pr-row"><b>{escape(k)} · {size}</b><strong>ca. {price}</strong></div><small>{unit_label(p, PRODUCTS[k][1])} · Kategorie ohne Filialbezug · nicht in der Summe</small></section>'
        )
        return
    reference_card(
        k, b, c, price, size, z, dist, src, day, start, unit_label(p, PRODUCTS[k][1])
    )
    if len(options) > 1:
        with st.expander(
            f"{k} · {len(options)} Ketten vergleichen",
            key="pack_more_" + k,
            on_change="rerun",
        ) as more:
            if more.open:
                for rate, chain, brand, d, target, source, stamp in options:
                    value = euro(pack_cents(k, rate))
                    st.html(f"""<div class="pr-card"><div class="pr-row">{shop_badge(chain)}<small>{escape(brand)}</small></div>
                    <div class="pr-row"><b>{size}</b><strong>{value}</strong></div>
                    <small>{unit_label(rate, PRODUCTS[k][1])} · {escape(source or "Richtwert")} {escape(stamp or "")}</small>
                    <small>📍 {escape(shop_street(chain, target[0], *target[2:]))}, {escape(target[1])} · {str(round(d, 1)).replace(".", ",")} km</small>{uber_button(chain, target[0], *target[2:])}</div>""")


def unit_label(rate, unit):
    from decimal import Decimal, ROUND_HALF_UP

    r = Decimal(str(rate)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{r:.2f} €/{unit}".replace(".", ",")


def reference_card(
    k, brand, chain, price, size, target, dist, source, stamp, start, grund=""
):
    badge = (
        "Kategorie · Richtwert"
        if brand == "Kategorievergleich"
        else "🌿 Eigenmarke · Richtwert"
    )
    with st.container(key="panel_ref_" + k):
        st.html(f"""<section class="pr-card">
        <div class="pr-row"><span class="pr-type">{badge}</span>{shop_badge(chain)}</div>
        <div class="pr-row"><div class="pr-product"><b>{escape(k.replace("-", " "))}</b><small>{escape(brand)} · {escape(size)}</small></div>
        <strong><span style="font-size:.87rem;letter-spacing:normal">ca.</span> {price}</strong></div>
        <small>{escape(grund)}</small>
        <div>📍 {str(round(dist, 1)).replace(".", ",")} km · {escape(shop_street(chain, target[0], *target[2:]))}, {escape(target[1])}</div>
        <small>{escape(source or "Richtwert")} {escape(stamp or "")} · nicht in der Summe</small></section>""")
        tea_routes(start, *target[2:])
        st.html(uber_button(chain, target[0], *target[2:]))


def shop_street(chain, street, lat, lon):
    # Die unveränderte Straße bleibt für Eingabe, SQLite und Routen erhalten.
    name = st.session_state.get("shop_names", {}).get((chain, street, lat, lon))
    street = display_address(street)
    if name and normal(name) != normal(chain):
        return f"{name} · {street}"
    return street


def umkreis(start):
    rows, status, pending = nearby(start)
    shops = []
    names = {}
    for dist, c, addr, y, x, name in rows:
        street, _, town = addr.partition(", ")
        names[c, street, y, x] = name
        shops.append((c, street, town, y, x))
    session = st.session_state
    session.filialen = shops
    session.shop_names = names
    city = (
        session.get("gps_city", "")
        if "gps_punkt" in session
        else session.get("manual_city", "Köln")
    )
    if not city and "gps_job" not in session:
        city = next((town_from(f) for f in shops if town_from(f)), "")
    if session.get("city") != city:
        session.status = []
    session.city = city

    with st.expander(
        f"{len(shops)} Filialen in deiner Nähe", icon=":material/storefront:"
    ):
        st.caption(status)
        st.caption(
            "5 km Luftlinie · Fußweg grob geschätzt mit Faktor 1,3. Tatsächliche Route über den Button prüfen. „Zentrum / Innenstadt“ steht für eine fehlende Straßenangabe. Die Route führt zu den hinterlegten Marktkoordinaten."
        )
        if shops:

            def group(shop):
                return shop[0] if shop[0] in MARKETS else LOCAL_MODE

            f = st.selectbox("Kette", ["Alle"] + sorted({group(s) for s in shops}))
            subset = [s for s in shops if f == "Alle" or group(s) == f]

            def label(s):
                dist = haversine(start, s[3:])
                name = names.get((s[0], s[1], s[3], s[4]), s[0])
                prefix = name if normal(name) == normal(s[0]) else f"{s[0]} · {name}"
                address = ", ".join(part for part in s[1:3] if part)
                return f"{prefix} · {address} · {dist:.2f} km"

            s = st.selectbox("Filialen nach Luftlinie", subset, format_func=label)
            st.text(label(s))
            st.caption(f"Zu Fuß ca. {1.3 * haversine(start, s[3:]):.1f} km")
            punkt = dict(lat=s[3], lon=s[4])
            st.html(f"""<div class="wege"><a href="{route(start, punkt, "transit")}" target="_blank" rel="noopener noreferrer">🚆 Bus &amp; Bahn</a>
            <a href="{route(start, punkt, "walking")}" target="_blank" rel="noopener noreferrer">📍 Fuß / Auto</a></div>""")
            st.html(uber_button(s[0], s[1], s[3], s[4]))
        else:
            st.info(
                "Filialsuche läuft …"
                if pending
                else "Keine Filialdaten im Umkreis verfügbar."
            )
    if pending:
        filialfortschritt(start)


@st.fragment(run_every=2)
def filialfortschritt(start):
    _, _, jobs, _, _ = resources()
    cell = tuple(round(q, 2) for q in start)
    job_key = ("shops_v5", *cell)
    if job_key not in jobs or jobs[job_key][1].done():
        st.rerun()
    st.caption("Filialen werden im Hintergrund aktualisiert …")


def resolve(text, exakt=True, *, online_tried=False):
    text = text.strip()
    if not text:
        raise ValueError("Bitte Adresse, Stadt oder PLZ eingeben.")
    if norm(text) == norm(START):
        return CENTER, "Köln"
    if normal(text) in CENTRES:
        city, y, x = CENTRES[normal(text)]
        return (y, x), city
    key = re.sub(r"^köln | köln$", "", norm(text))
    if key in PLZ:
        return PLZ[key], "Köln"
    for name, p in PLACES.items():
        if normal(name) == normal(key):
            return p, "Köln"
    codes = offline()[1]
    if text in codes:
        city, y, x = codes[text]
        return (y, x), city
    if exakt and not online_tried:
        try:
            return locate(text)
        except (
            requests.RequestException,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
        ):
            pass
    if re.search(r"\b(köln|koeln)\b", text, re.I) or any(
        c in PLZ for c in re.findall(r"\b\d{5}\b", text)
    ):
        try:
            return standort(text, exakt), "Köln"
        except (ValueError, OSError, KeyError, TypeError):
            pass
    raise ValueError(
        "Ort nicht gefunden. Bitte Online-Suche aktivieren und Straße, PLZ und Stadt prüfen."
    )


def suche_ort(text, exakt):
    return resolve(text, exakt)[0]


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


# Separate Modellwerte, keine Übernahme bestätigter Filialpreise.
for product, chain, brand, unit, price in list(SEED):
    if chain == "ALDI SÜD":
        SEED.append((product, "ALDI NORD", "ALDI Nord Eigenmarke", unit, price))
        SEED.append((product, "ALDI", "ALDI Eigenmarke", unit, price))


# Verkaufseinheiten und bundesweite Modellpreise in Cent je Packung.
# Reihenfolge: REWE, ALDI Süd, Lidl, Netto, EDEKA, Kaufland, Penny, ALDI Nord.
OBST_PREISE = """Zitronen|Zitrone,Zitronennetz,Zitronen Netz,Zitronen im Netz,Netzzitronen|500 g|Netz|129 119 119 129 139 119 129 119
Bio-Zitronen|Bio Zitrone,Biozitronen,Biozitrone,Bio Zitronennetz|500 g|Netz|149 139 139 149 149 139 149 139
Mandarinen|Mandarine|1 kg|Netz|249 229 229 239 249 229 239 229
Clementinen|Clementine,Klementinen,Klementine|1 kg|Netz|229 199 199 219 229 199 219 199
Orangen|Orange,Apfelsine,Apfelsinen,Orangennetz|1,5 kg|Netz|269 249 249 259 279 249 259 249
Bananen|Banane|1 kg|lose|129 119 129 129 139 119 129 119
Äpfel|Apfel,Aepfel|1 kg|Beutel|199 189 189 199 219 179 199 189
Birnen|Birne|1 kg|Beutel|269 249 249 259 269 249 259 249
Erdbeeren|Erdbeere|500 g|Schale|299 279 279 299 299 279 299 279
Blaubeeren|Blaubeere,Heidelbeere,Heidelbeeren,Kulturheidelbeeren|500 g|Schale|449 399 399 429 449 399 429 399
Trauben|Traube,Weintrauben,Weintraube,Tafeltrauben|500 g|Schale|199 179 179 199 199 179 199 179
Avocado|Avocados,Hass Avocado|1 Stück| |119 99 99 109 129 99 109 99
Kartoffeln|Kartoffel,Speisekartoffeln,Kartoffelsack|2 kg|Sack|249 219 219 229 249 199 229 219
Zwiebeln|Zwiebel,Speisezwiebeln,Zwiebelnetz|1 kg|Netz|129 109 109 119 129 99 119 109
Möhren|Karotten,Karotte,Möhre,Moehren|1 kg|Beutel|119 99 99 109 129 99 109 99
Gurke|Gurken,Salatgurke,Salatgurken,Schlangengurke|1 Stück| |89 79 79 89 99 69 89 79
Tomaten|Tomate,Rispentomaten,Rispentomate,Rispen Tomaten|500 g|Schale|159 139 139 149 169 129 149 139
Paprika|Paprika Mix,Paprikamix,Paprika Tricolor,Spitzpaprika|500 g|Packung|179 159 159 169 199 149 169 159
Eisbergsalat|Eisberg Salat,Salat,Eissalat|1 Stück| |109 99 99 109 119 89 109 99
Kopfsalat|Kopf Salat|1 Stück| |119 109 109 119 129 109 119 109
Brokkoli|Broccoli|500 g|Stück|169 149 149 159 169 149 159 149"""


def sales_units():
    sizes = {
        line.split("|")[0]: (line.split("|")[3].replace(".", ","), "")
        for line in DRINKS.splitlines()
    }
    for size, names in {
        "1 Stück": "Brötchen",
        "10 Stück": "Eier",
        "100 g": "Schokolade Salami",
        "125 g": "Mozzarella",
        "150 g": "Chips Thunfisch",
        "200 g": "Sahne Frischkäse Kekse Fruchtgummi Erdnüsse Schinken",
        "250 g": "Butter Salzstangen Lebkuchen Lachs",
        "255 g": "Kidneybohnen",
        "285 g": "Mais",
        "300 g": "Pizza",
        "400 g": "Dosentomaten Käse Bratwurst",
        "450 g": "Rahmspinat Fischstäbchen",
        "500 g": "Nudeln Quark Joghurt Haferflocken Salz Toast Brot Honig Nusscreme Margarine Linsen Hackfleisch Pute Schweineschnitzel Forelle",
        "600 g": "Hähnchen",
        "680 g": "Rotkohl",
        "750 g": "Klöße Müsli Tiefkühlgemüse",
        "1 kg": "Christstollen Reis Basmatireis Mehl Zucker Pommes Schweinebraten",
        "2 kg": "Ente",
        "4 kg": "Gans",
        "1 l": "Milch Rapsöl Sonnenblumenöl Eis",
        "750 ml": "Olivenöl",
        "450 g Glas": "Marmelade",
        "250 g Steak": "Rinderfilet",
    }.items():
        for k in names.split():
            size_bits = size.split()
            sizes[k] = (" ".join(size_bits[:2]), " ".join(size_bits[2:]))
    return sizes


SIZES = sales_units()
PRODUCE = {}
for line in OBST_PREISE.splitlines():
    k, aliases, size, kind, values = line.split("|")
    unit = "Stück" if size == "1 Stück" else "kg"
    PRODUCTS[k] = (DEPTS[0], unit, {norm(w) for w in [k, *aliases.split(",")]})
    SIZES[k] = (size, kind.strip())
    PRODUCE[k] = list(map(int, values.split()))
GROUPS["obst"] = (
    "Bananen Äpfel Birnen Zitronen Bio-Zitronen Mandarinen Orangen Clementinen Erdbeeren Blaubeeren Trauben Avocado"
)
GROUPS["obst und gemüse"] = " ".join(PRODUCE)
GROUPS["gemüse"] = " ".join(k for k in PRODUCE if k not in GROUPS["obst"].split())


def pack_title(k):
    size, form = SIZES[k]
    if not form or form == "lose":
        return (size + " " + form).strip()
    return size.replace(" ", "-") + "-" + form


def pack_cents(k, rate):
    from decimal import Decimal, ROUND_HALF_UP

    n, u = basis(SIZES[k][0])
    if u != PRODUCTS[k][1]:
        raise ValueError(k)
    return int(
        (Decimal(str(rate)) * Decimal(str(n)) * 100).quantize(
            Decimal(1), rounding=ROUND_HALF_UP
        )
    )


def expand_references():
    chains = CHAINS + ["ALDI NORD"]
    labels = [
        "ja!",
        "ALDI Süd",
        "Lidl",
        "Netto",
        "Gut & Günstig",
        "K-Classic",
        "Penny",
        "ALDI Nord",
    ]
    old = []
    rates = {}
    general = {
        "Altbier": 1.58,
        "Weinaperitif": 9.32,
        "Alkoholfreier-Mix": 3.0,
        "Kölsch": 1.98,
    }
    for k, c, b, u, p in SEED:
        if c == "*" and k in SIZES and k not in TEA_RANGE and k != "Tee":
            general[k] = p
        if k in PRODUCE:
            old.append((k, c, b, u, p))
        elif k in SIZES and k not in TEA_RANGE and k != "Tee" and c != "*":
            rates.setdefault(k, []).append(p)
    SEED[:] = [r for r in SEED if r[0] not in PRODUCE]
    for k, prices in PRODUCE.items():
        qty, u = basis(SIZES[k][0])
        for c, brand, cents in zip(chains, labels, prices):
            SEED.append((k, c, brand, u, cents / 100 / qty))
        SEED.append((k, "ALDI", "ALDI", u, prices[1] / 100 / qty))
    # Fehlende Ketten bekommen den Median der Modellpreise, keine fremden Filialpreise.
    known = {(r[0], r[1]) for r in SEED}
    for k, values in rates.items():
        for c, brand in zip(chains, labels):
            if (k, c) not in known:
                SEED.append((k, c, brand, PRODUCTS[k][1], median(values)))
    for k, rate in general.items():
        if k not in rates:
            # Keine konkrete Handelmarke oder lokale Verfügbarkeit unterstellen.
            for c in chains:
                SEED.append((k, c, "Kategorievergleich", PRODUCTS[k][1], rate))
    for k in ("Cola", "Kaffee", "Milch", "Kölsch"):
        SEED.append(
            (
                k,
                "Globus",
                "Kategorievergleich" if k == "Kölsch" else "Globus / Korrekt",
                PRODUCTS[k][1],
                median([p for item, c, b, u, p in SEED if item == k and c != "*"]),
            )
        )
    SEED.append(("Pfefferminztee", "Globus", "Globus / Korrekt", "25 Beutel", 0.99))
    return old


def setup(db, heute):
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS mode_aktionen(
            id INTEGER PRIMARY KEY, region TEXT NOT NULL, kette TEXT NOT NULL,
            sortiment TEXT NOT NULL, aktion TEXT NOT NULL, von TEXT NOT NULL, bis TEXT NOT NULL,
            UNIQUE(region,kette,sortiment,aktion,von,bis), CHECK(von<=bis))""")
        db.execute("""CREATE TABLE IF NOT EXISTS frische_referenz(
           produkt TEXT,kette TEXT,art TEXT,marke TEXT,gramm INTEGER CHECK(gramm>0),
           cent INTEGER CHECK(cent>0),PRIMARY KEY(produkt,kette,art))""")
        db.executemany(
            "INSERT OR IGNORE INTO frische_referenz VALUES(?,?,?,?,?,?)", fresh_seed()
        )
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
        if not db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='radar_meta'"
        ).fetchone() or not meta(db, "pack_v1"):
            # Nur die unveränderten alten Schätzwerte aktualisieren.
            new = {(k, c): (b, p) for k, c, b, u, p in SEED if k in PRODUCE}
            for k, c, b, u, p in OLD_PRODUCE:
                if (k, c) in new:
                    db.execute(
                        """UPDATE koeln_referenz SET marke=?,preis=? WHERE produkt=? AND kette=? AND marke=? AND einheit=? AND preis=? AND quelle='Schätzwert' AND stand IS NULL""",
                        (*new[k, c], k, c, b, u, p),
                    )
        db.executemany(
            "INSERT OR IGNORE INTO koeln_referenz(produkt,kette,marke,einheit,preis) VALUES(?,?,?,?,?)",
            SEED,
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS radar_meta (name TEXT PRIMARY KEY, wert TEXT)"
        )
        db.execute(
            "INSERT OR IGNORE INTO radar_meta(name,wert) VALUES('pack_v1','true')"
        )
        db.execute(
            """CREATE TABLE IF NOT EXISTS filialen (
            markt TEXT PRIMARY KEY, strasse TEXT, plz TEXT, lat REAL, lon REAL)"""
        )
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
        if "region" not in [r[1] for r in db.execute("PRAGMA table_info(angebote)")]:
            db.execute(
                "ALTER TABLE angebote ADD COLUMN region TEXT NOT NULL DEFAULT 'koeln'"
            )
        db.execute(
            "CREATE INDEX IF NOT EXISTS nach_region ON angebote(region,gueltig_bis)"
        )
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


def uber_url(name, lat, lon):
    """Übermittelt nur das Marktziel. Den Abholort ermittelt Uber selbst."""
    if not (
        all(type(v) in (float, int) and math.isfinite(v) for v in (lat, lon))
        and -90 <= lat <= 90
        and -180 <= lon <= 180
    ):
        return "", False
    params = {
        "action": "setPickup",
        "pickup": "my_location",
        "dropoff[latitude]": str(lat),
        "dropoff[longitude]": str(lon),
        "dropoff[nickname]": name,
    }
    query = urlencode(params, quote_via=quote, safe="")
    direct = "https://m.uber.com/ul/?" + query
    template = partner_link(UBER_PARTNER_URL)
    if not template:
        return direct, False
    parts = urlsplit(template)
    if parts.hostname == "m.uber.com" and parts.path.rstrip("/") == "/ul":
        extra = [
            (k, v)
            for k, v in parse_qsl(parts.query, keep_blank_values=True)
            if k not in params and not k.startswith(("pickup[", "dropoff["))
        ]
        return parts._replace(
            query=urlencode([*extra, *params.items()], quote_via=quote)
        ).geturl(), True
    # Signierte Links ohne vereinbarte Platzhalter unverändert lassen.
    values = {"uber_url": direct, "lat": str(lat), "lon": str(lon), "name": name}
    url = re.sub(
        r"\{(uber_url|lat|lon|name)\}", lambda m: quote(values[m[1]], safe=""), template
    )
    if not partner_link(url) or urlsplit(url).netloc != parts.netloc:
        return direct, False
    return url, True


def uber_button(chain, street, lat, lon):
    name = (
        st.session_state.get("shop_names", {}).get((chain, street, lat, lon)) or chain
    )
    url, affiliate = uber_url(name, lat, lon)
    if not url:
        return ""
    label = "Anzeige / Affiliate-Link" if affiliate else "Anzeige · Uber"
    return (
        f'<div class="pr-uber"><small>{label}</small>'
        f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer sponsored nofollow" '
        f'title="{escape(name, quote=True)}">🚕 Mit Uber hinfahren</a></div>'
    )


def uber_offer(offer):
    return uber_button(offer["markt"], offer["strasse"], offer["lat"], offer["lon"])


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
        re.escape(term).replace(r"\ ", r"[\s–—-]+").replace(r"\-", r"[\s–—-]*")
        for term in sorted(
            NF_NAMES
            | {
                a
                for terms in NF_TERMS.values()
                for a in terms
                if a not in ("AA", "AAA")
            },
            key=len,
            reverse=True,
        )
    )
    + "|"
    + "|".join(
        re.escape(term).replace(r"\ ", r"[\s–—-]+")
        for line in FRISCH.splitlines()
        for term in line.split("|")[1].split(",")
    )
    + "|"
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


OLD_PRODUCE = expand_references()
register_pantry()
# Bestehende Referenzdaten bleiben für die Vergleiche in SQLite pflegbar.
for item in ("Milch", "Kaffee", "Kölsch", "Pfefferminztee"):
    tea = item == "Pfefferminztee"
    prices = {}
    for product, chain, brand, unit, rate in SEED:
        if product != item or chain == "*" or (tea and unit != "25 Beutel"):
            continue
        prices[chain] = round(rate * 100) if tea else pack_cents(item, rate)
    STANDARD_PREISE[item] = dict(
        menge="25 Beutel" if tea else pack_title(item), cent=prices
    )
STANDARD_PREISE["Coca-Cola"] = dict(
    menge="1,5 l", cent={c: 189 for c in CHANNELS[0] + CHANNELS[1]}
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


def pantry_line(text, require_size=False):
    if pantry_product(text):
        return True
    # Bei unbekannten Waren können Merkmal und Warengruppe den PDF-Import
    # unterstützen. Vor der Übernahme müssen eine Menge und ein Preis vorliegen.
    if require_size and not basis(text):
        return False
    key, core, attrs = food_words(text)
    return bool(
        core
        and len(core.split()) <= 10
        and (attrs or similar_group(text) != "Alltagsartikel")
    )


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
                if (
                    not WARE.search(links)
                    and nf_item(links) not in MODE_ITEMS
                    and not pantry_line(links, require_size=True)
                ):
                    continue
                m = MENGE.search(links)
                menge = (
                    m[0]
                    if m
                    else (
                        "1 Stück"
                        if nf_item(links)
                        or any(has(normal(links), normal(b)) for b in NF_NAMES)
                        else ""
                    )
                )
                name = MENGE.sub("", links).strip(" -*:;€|")
                if (
                    nf_item(links)
                    and nf_item(links) not in BEAUTY
                    and m
                    and basis(m[0])
                    and basis(m[0])[1] in ("kg", "l")
                ):
                    name = links.strip(" -*:;€|")
                    menge = "1 Stück"
                preis = f"{p[1]},{p[2]}"
                zeilen.append(f"{name.replace(';', ' ')}; {menge}; {preis}")
            block = (
                block[-180:]
                if WARE.search(block)
                or nf_item(block) in MODE_ITEMS
                or pantry_line(block)
                else ""
            )
    return "\n".join(dict.fromkeys(zeilen))


def speichern(db, text, markt, art, von, bis, city="Köln"):
    if not city_key(city):
        raise ValueError("Bitte zuerst den Ort auswählen.")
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
                AND art=? AND region=?""",
                (*r, city_key(city)),
            ).fetchone():
                db.execute(
                    "INSERT INTO angebote(produkt,menge,preis_cent,markt,gueltig_von,gueltig_bis,art,region) VALUES(?,?,?,?,?,?,?,?)",
                    (*r, city_key(city)),
                )


FEEDS = {
    "C&A": (None, "c-und-a", "DE-14461"),
    "H&M": (None, "modehaeuser", "DE-26890693"),
    "Takko Fashion": (None, "takko-de", "DE-262094549"),
    "Ernsting's family": (None, "ernstings-family", "DE-25678496"),
    "Primark": (None, "primark", "DE-134416632"),
    "Peek & Cloppenburg": (None, "peekcloppenburg-de", "DE-99199289"),
    "Deichmann": (None, "deichmann-de", "DE-1082"),
    "TK Maxx": (None, "tk-maxx-de", "DE-131359365"),
    "Zara": (None, "zara", "DE-575099155"),
    "Alnatura": (None, "alnatura-de", "DE-78"),
    "Globus": (None, "globus-de", "DE-982"),
    "Action": (None, "action", "DE-690854387"),
    "TEDi": (None, "tedi-de", "DE-83484213"),
    "KiK": (None, "kik-de", "DE-1011"),
    "KODI": (None, "kodi-de", "DE-78829299"),
    "Woolworth": (None, "woolworth-de", "DE-1080"),
    "Mäc-Geiz": (None, "maecgeiz-de", "DE-1015"),
    "toom": (None, "toombaumarkt-de", "DE-23108525"),
    "OBI": (None, "obi-de", "DE-1042"),
    "BAUHAUS": (None, "bauhaus-de", "DE-92"),
    "HORNBACH": (None, "hornbach-de", "DE-992"),
    "Hagebau": (None, "hagebau-de", "DE-24531928"),
    "Hellweg": (None, "hellweg-de", "DE-987"),
    "Globus Baumarkt": (None, "globusbaumarkt-de", "DE-983"),
    "MediaMarkt": (None, "media-markt", "DE-1024"),
    "Saturn": (None, "media-markt", "DE-1024"),
    "Expert": (None, "expert", "DE-32258361"),
    "Euronics": (None, "euronics-de", "DE-978"),
    "dm": (None, "dm-de", "DE-909"),
    "Rossmann": (None, "rossmann-de", "DE-1064"),
    "Müller": (None, "muellerdrog-de", "DE-1030"),
    "HIT": (None, "hit-de", "DE-84251754"),
    "Penny": (None, "penny", "DE-1050"),
    "ALDI NORD": (None, "aldinord-de", "DE-75"),
    "Norma": (None, "norma-de", "DE-78"),
    "tegut": (None, "tegut-de", "DE-13901552"),
    "Denns": (None, "dennsbiomarkt-de", "DE-416515405"),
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


def abruf(
    markt,
    heute,
    filialurl=None,
    info_lokal=None,
    ids=None,
    f=None,
    city="Köln",
    flyers=None,
):
    pfad, ersatz, kennung = FEEDS[markt]
    slug = city_key(city)
    if not slug:
        return []
    urls = ["https://www.meinprospekt.de/" + slug + "/" + ersatz]
    if pfad:
        urls.insert(0, "https://www.kaufda.de/" + slug.title() + "/" + pfad)
    if filialurl:
        urls = [filialurl] + urls
    ergebnis = {}
    for url in urls:
        try:
            info = info_lokal if url == filialurl else seite(url)
            if city_key(info["city"]["name"]) != slug:
                continue
            rows = []
            if flyers is not None:
                for group in (info.get("brochures") or {}).values():
                    if not isinstance(group, list):
                        continue
                    for entry in group:
                        try:
                            if entry["publisher"]["id"] != kennung:
                                continue
                            begin, end = (
                                tag(entry["validFrom"]),
                                tag(entry["validUntil"]),
                            )
                            title = str(entry["title"]).strip()[:120]
                            if title and begin <= heute <= end:
                                flyers.add(
                                    (
                                        markt,
                                        title,
                                        begin.isoformat(),
                                        end.isoformat(),
                                        url,
                                    )
                                )
                        except (KeyError, ValueError, TypeError):
                            continue
            for o in ((info.get("offers") or {}).get("main") or {}).get("items", []):
                try:
                    if (
                        f
                        and url != filialurl
                        and o.get("parentContent", {}).get("id") not in ids
                    ):
                        continue
                    if o["publisherId"] != kennung or (
                        markt == "Alnatura"
                        and normal(o.get("publisherName") or "") != "alnatura"
                    ):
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
                    if item := nf_item(name):
                        kat = NF_GROUPS[item]
                        if item in MODE_ITEMS:
                            name = style_title(name, o.get("description") or "")
                        if item not in BEAUTY and (
                            menge == "k. A."
                            or (basis(menge) and basis(menge)[1] in ("kg", "l"))
                        ):
                            menge = "1 Stück"
                    if markt in ("MediaMarkt", "Saturn") and not nf_item(name):
                        kat = "Elektronik"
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
                            (
                                filialurl
                                or (
                                    markt + ":" + kennung
                                    if markt == "Saturn"
                                    else kennung
                                )
                            )
                            + ":"
                            + o["id"],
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


def eintragen(db, rows, city="Köln"):
    with db:
        for r in rows:
            if not r[9]:
                ident = json.dumps(
                    [r[0].casefold(), r[1].casefold(), r[3], r[5], r[8], r[10]]
                )
                r = (*r[:9], hashlib.sha256(ident.encode()).hexdigest(), r[10])
            r = (*r[:10], None, r[10]) if r[8] and r[6] != "Vor Ort" else (*r, None)
            region = city_key(city)
            if region != "koeln":
                r = (*r[:9], region + ":" + r[9], *r[10:])
            r = (*r, region)
            db.execute(
                """INSERT INTO angebote
                (produkt,menge,preis_cent,markt,gueltig_von,gueltig_bis,art,kategorie,quelle,webid,filiale,preisfiliale,region)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(webid) DO UPDATE SET
                produkt=excluded.produkt, menge=excluded.menge, preis_cent=excluded.preis_cent,
                gueltig_von=excluded.gueltig_von, gueltig_bis=excluded.gueltig_bis,
                art=excluded.art, kategorie=excluded.kategorie, quelle=excluded.quelle,
                filiale=excluded.filiale, preisfiliale=excluded.preisfiliale WHERE excluded.preis_cent <= angebote.preis_cent
                OR angebote.gueltig_bis < excluded.gueltig_von OR excluded.art='Vor Ort'""",
                r,
            )


def aktualisieren(db, heute, city="Köln"):
    status = []
    flyers = {m: set() for m in FASHION_RULES}
    with ThreadPoolExecutor(max_workers=5) as pool:
        jobs = {
            m + " · " + city: pool.submit(
                abruf, m, heute, city=city, flyers=flyers.get(m)
            )
            for m in FEEDS
        }
        tea_jobs = []
        if city_key(city) == "koeln":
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
                    eintragen(db, rows, city)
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
    key = city_key(city) + ":mode_flyers"
    notices = {
        tuple(row)
        for row in meta(db, key, [])
        if row[3] >= heute.isoformat() and not flyers.get(row[0])
    }
    with db:
        setze(db, key, sorted(notices.union(*flyers.values())))
    return status


def local_markets():
    return MARKETS + sorted(
        {
            c
            for c, *_ in st.session_state.get("filialen", [])
            if c not in MARKETS and c != LOCAL_MODE
        }
    )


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
    city = st.session_state.get("city", "")
    for f in st.session_state.get("filialen", []):
        if f[0] == markt and normal(ort) in {normal(f[1]), normal(f[1] + " " + f[2])}:
            return f[1:]
    if not re.search(r"\b\d{1,4}[a-z]?\b", ort, re.I):
        raise ValueError("Bitte Straße und Hausnummer angeben.")
    query = (
        ort
        if re.search(r"\b\d{5}\b", ort) or normal(city) in normal(ort)
        else ort + ", " + city
    )
    point, town = resolve(query)
    return (ort.split(",")[0], " ".join(re.findall(r"\b\d{5}\b", ort) + [town]), *point)


SALE_GROUPS = {
    "Alle Modeartikel": MODE_ITEMS,
    "Strickwaren": MODE_GROUPS["strickwaren"],
    "Bekleidung": MODE_GROUPS["kleidung"],
    "Schuhe": FOOTWEAR,
    "Streetwear": STREETWEAR,
    "Accessoires": ACCESSORIES,
}


def sale_season(today):
    if today.month in (12, 1, 2):
        return "Winterschlussverkauf"
    if today.month in (6, 7, 8):
        return "Sommerschlussverkauf"
    return "Mid-Season-Sale"


def sale_link(chain):
    url = "https://www.google.de/search?" + urlencode(
        {"q": f"{chain} Sale Damen Herren"}
    )
    return f'<a class="sale-link" href="{escape(url)}" target="_blank" rel="noopener noreferrer nofollow">Aktuelle Sale-Angebote bei {escape(chain)} ↗</a>'


def fashion_links(chain, search, today=None):
    if chain not in FASHION_RULES:
        return search
    season = sale_season(today or datetime.now(BERLIN).date())
    return (
        f'<div class="sale-season"><span>SALE · {season}</span>'
        "<small>Saisonaler Sale / Rabattaktion möglich</small></div>"
        f'<div class="sale-actions"><div>{search}</div>{sale_link(chain)}</div>'
    )


def save_sale(db, city, chain, scope, details, begin, end):
    details = " ".join(details.split())
    region = city_key(city)
    if not region or chain not in FASHION_RULES or scope not in SALE_GROUPS:
        raise ValueError("Bitte Ort, Modekette und Warengruppe prüfen.")
    if not details or len(details) > 180:
        raise ValueError("Bitte eine Aktion mit höchstens 180 Zeichen eintragen.")
    if not begin or not end or end < begin:
        raise ValueError("Das Enddatum muss am oder nach dem Startdatum liegen.")
    with db:
        cursor = db.execute(
            """INSERT OR IGNORE INTO mode_aktionen
        (region,kette,sortiment,aktion,von,bis) VALUES (?,?,?,?,?,?)""",
            (region, chain, scope, details, begin.isoformat(), end.isoformat()),
        )
    return bool(cursor.rowcount)


def sale_form(db, heute):
    city = st.session_state.get("city", "")
    with st.form("mode_rabatt"):
        st.subheader("Mode-Rabattaktion eintragen")
        st.caption(
            "Die Aktion ist für alle Tester in der aktuellen Prospektregion sichtbar, wenn eine Filiale der Kette im Umkreis liegt. Bitte nur veröffentlichte Aktionen eintragen."
        )
        chains = sorted(FASHION_RULES, key=str.casefold)
        chain = st.selectbox(
            "Modekette", chains, index=chains.index("C&A"), key="sale_chain"
        )
        scope = st.selectbox("Gilt für", list(SALE_GROUPS), key="sale_scope")
        details = st.text_input(
            "Rabattaktion",
            placeholder="z. B. 20 % auf Strickwaren",
            max_chars=180,
            key="sale_details",
        )
        begin = st.date_input(
            "Aktionsbeginn", heute, format="DD.MM.YYYY", key="sale_from"
        )
        end = st.date_input(
            "Aktionsende",
            heute + timedelta(days=6),
            min_value=heute,
            format="DD.MM.YYYY",
            key="sale_until",
        )
        submitted = st.form_submit_button(
            "Rabattaktion speichern", disabled=not city, width="stretch"
        )
    if submitted:
        try:
            if save_sale(db, city, chain, scope, details, begin, end):
                st.success(f"Aktion für {city} gespeichert.")
            else:
                st.info("Diese Aktion ist bereits eingetragen.")
        except ValueError as exc:
            st.warning(str(exc))
        except sqlite3.Error:
            st.error("Speichern fehlgeschlagen. Bitte erneut versuchen.")


def active_sales(db, heute, city, nearby_chains, queries):
    day = heute.isoformat()
    rows = db.execute(
        """SELECT kette,sortiment,aktion,von,bis FROM mode_aktionen
    WHERE region=? AND ? BETWEEN von AND bis ORDER BY bis,id DESC""",
        (city_key(city), day),
    )
    for chain, scope, details, begin, end in rows:
        if chain not in nearby_chains or scope not in SALE_GROUPS:
            continue
        for query in queries:
            if sports_shop(chain) and not sports_search(query):
                continue
            items = mode_targets(query) & SALE_GROUPS[scope]
            if any(chain in STANDARD_PREISE[item]["cent"] for item in items):
                yield chain, scope, details, begin, end
                break


def show_sales(db, heute, nearby_chains, queries):
    sales = list(active_sales(db, heute, st.session_state.city, nearby_chains, queries))
    if not sales:
        return
    st.subheader("Aktuelle Modeaktionen in deiner Nähe")
    st.caption(
        "Manuell eingetragen · Konditionen vor Ort prüfen. Rabatte sind nicht in die Einkaufssumme eingerechnet."
    )
    for chain, scope, details, begin, end in sales:
        period = (
            f"{date.fromisoformat(begin):%d.%m.%Y} – {date.fromisoformat(end):%d.%m.%Y}"
        )
        st.html(
            f'<section class="pr-card sale-note"><div class="pr-row">{shop_badge(chain)}<small>{period}</small></div>'
            f"<b>{escape(details)}</b><small>{escape(scope)}</small>{sale_link(chain)}</section>"
        )


def schnell(db, heute):
    with st.form("vorort"):
        st.subheader("Lokalen Markt-Preis eintragen")
        markt = st.selectbox("Markt", local_markets())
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
            st.session_state.city,
        )
        st.session_state.preise = "Web und PDF"
        st.success(
            f"{markt} · {f[0]} · {artikel} für {euro(round(preis * 100))} gespeichert."
        )
    except (ValueError, sqlite3.Error) as e:
        st.warning(str(e))


def upload(db, heute):
    with st.expander("Prospekte & Schnelleingabe", icon=":material/receipt_long:"):
        st.button(
            "Aktuelle regionale Wochenprospekte abrufen",
            disabled=not st.session_state.city,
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
        if st.session_state.city == "Köln":
            st.markdown(
                "[EDEKA Zickuhr · Originalprospekt](https://www.edeka.de/maerkte/070992/prospekte/)"
            )
        st.caption(
            "Prospektregion · " + (st.session_state.city or "Ort noch unbekannt")
        )
        schnell(db, heute)
        sale_form(db, heute)
        st.subheader("PDF manuell hochladen")
        markt = st.selectbox("Händler für den Prospekt", local_markets())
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
                speichern(db, text, markt, art, von, bis, st.session_state.city)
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
        st.caption(
            "Im Browser über Teilen oder Menü zum Startbildschirm hinzufügen. Für automatisches GPS ist HTTPS nötig."
        )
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
    zeilen = ["PREISRADAR"]
    markt = None
    for a, km, key in sorted(
        korb, key=lambda x: (x[0]["markt"], x[0]["strasse"], x[0]["produkt"])
    ):
        if markt != (a["markt"], a["strasse"], a["plz"]):
            markt = (a["markt"], a["strasse"], a["plz"])
            zeilen += [
                "",
                a["markt"],
                f"{shop_street(a['markt'], a['strasse'], a['lat'], a['lon'])}, {a['plz']}",
            ]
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
    st.caption("Text kopieren und in WhatsApp oder Notizen einfügen.")
    st.code(text, language=None, wrap_lines=True)


def reset():
    for k in list(st.session_state):
        if k.startswith("korb_"):
            st.session_state[k] = False


CHIPS = [
    ("Pfefferminztee", "Pfefferminztee", "spa"),
    ("Kölsch", "Kölsch", "sports_bar"),
    ("Coca-Cola", "Coca-Cola", "local_drink"),
    ("Milch & Butter", "Milch\nButter", "breakfast_dining"),
    ("Kaffee", "Kaffee", "coffee"),
    ("Top-Angebote heute", None, "local_fire_department"),
    ("🥩 Fleischtheke", "Fleischtheke", None),
    ("🧀 Käsetheke", "Käsetheke", None),
    ("🐟 Fischabteilung", "Fischabteilung", None),
    ("👕 Mode", "Mode", None),
    ("👟 Schuhe", "Schuhe", None),
    ("Drogerie", "Drogerie", None),
    ("Parfüm / Kosmetik", "Parfüm / Kosmetik", None),
]
SHOP_COLORS = {
    "REWE": ("#c32333", "white"),
    "Kaufland": ("#c6172c", "white"),
    "Lidl": ("#174d9b", "white"),
    "Netto": ("#ffe175", "#9b141a"),
    "Penny": ("#ae1722", "#fff288"),
    "EDEKA": ("#ffda4b", "#113f89"),
    "Norma": ("#ab4015", "white"),
    "Denns": ("#706021", "white"),
}


def jump_to_prices():
    st.session_state.scroll_results = uuid4().hex


def chip_action(item):
    s = st.session_state
    if item == "back":
        s.scroll_results = "back" + uuid4().hex
        s.zettel = s.pop("saved_list", s.zettel)
        s.pop("browse", None)
        return
    jump_to_prices()
    s.setdefault("saved_list", s.zettel)
    s.browse = item
    s.zettel = CHIPS[item][1] or s.saved_list


def edit_list():
    s = st.session_state
    s.pop("browse", None)


def use_list():
    st.session_state.pop("saved_list", None)
    st.session_state.pop("browse", None)


def quick_start():
    s = st.session_state
    st.html('<div class="pr-title">Was möchtest du einkaufen?</div>')
    with st.container(horizontal=True, key="schnell"):
        for i, (label, _, icon) in enumerate(CHIPS):
            key = (
                "active" if s.get("browse") == i else ("top" if i == 5 else f"chip_{i}")
            )
            st.button(
                label,
                key=key,
                icon=f":material/{icon}:" if icon else None,
                on_click=chip_action,
                args=(i,),
            )
    if "saved_list" in s:
        with st.container(horizontal=True):
            st.button(
                "Zurück zu meiner Liste",
                icon=":material/undo:",
                on_click=chip_action,
                args=("back",),
            )
            if s.get("browse") != 5 and s.zettel != s.saved_list:
                st.button("Für diese Sitzung übernehmen", on_click=use_list)


def shop_badge(chain):
    bg, fg = SHOP_COLORS.get(
        chain,
        ("#154980", "white") if chain.startswith("ALDI") else ("#0f5132", "white"),
    )
    return f'<span class="pr-shop" style="background:{bg};color:{fg}">{escape(chain)}</span>'


def comparison(a, rows):
    # Separater Kartenvergleich. Die Warenkorbrechnung bleibt unverändert.
    if a["art"] in ("Bestand", "Beispiel") or not a["menge"] or a["menge"] == "k. A.":
        return None
    prices = [
        b["preis_cent"]
        for b, _ in rows
        if b["art"] not in ("Bestand", "Beispiel")
        and b["markt"] != a["markt"]
        and b["produkt"].casefold() == a["produkt"].casefold()
        and b["menge"] == a["menge"]
    ]
    if not prices or min(prices) < a["preis_cent"]:
        return None
    return max(prices) - a["preis_cent"]


def today_cards(local, start):
    st.subheader("Top-Angebote heute")
    st.button(
        "Zurück zu meiner Liste",
        key="top_return",
        on_click=chip_action,
        args=("back",),
        icon=":material/undo:",
    )
    groups = {}
    for a, d in local:
        if a["art"] in (WOCHE, AKTION, "Kurzaktion"):
            groups.setdefault((a["produkt"].casefold(), a["menge"]), []).append((a, d))
    if not groups:
        st.info(
            "Für deine Auswahl sind heute noch keine gültigen Prospektangebote im Umkreis verfügbar. Du kannst die Prospekte unten aktualisieren."
        )
        return
    deals = []
    for group in groups.values():
        a, d = min(group, key=lambda pair: (pair[0]["preis_cent"], pair[1]))
        diff = comparison(a, group)
        deals.append((a, d, diff))
    deals.sort(key=lambda deal: (-(deal[2] or 0), deal[0]["art"] == WOCHE, deal[1]))
    st.caption(
        "Bis zu zehn aktuelle Prospektangebote. Die größten belegten Preisunterschiede stehen zuerst, danach kurze Aktionen und nahe Märkte."
    )
    for a, d, diff in deals[:10]:
        karte(a, d, start, None, diff)


def karte(a, km, start, key, diff=None, scope=""):
    dist = f"{km:.1f}".replace(".", ",")
    bis = date.fromisoformat(a["gueltig_bis"])
    art = escape(a["art"])
    if a["art"] == AKTION:
        art = "<mark>⚡ Preissensation</mark>"
    if a["art"] == "Kurzaktion":
        art = "<mark>⚡ Kurzaktion</mark>"
    quelle = ""
    if a["quelle"]:
        label = "Preisquelle" if a["preisfiliale"] else "Regionalangebot"
        quelle = f' · <a href="{escape(a["quelle"])}" target="_blank" rel="noopener noreferrer">{label}</a>'
    with st.container(border=False, key=f"panel_{scope}{a['id']}_{hash(key)}"):
        fertig = bool(key and st.session_state.get(key, False))
        if a["art"] in ("Beispiel", "Bestand"):
            label = f'<span class="pr-tag">{art}</span>'
        elif seasonal(a.get("gruppe"), datetime.now(BERLIN).date()) and a["art"] in (
            WOCHE,
            AKTION,
            "Kurzaktion",
        ):
            label = '<span class="pr-best">Saisonangebot</span>'
        elif diff is not None:
            label = '<span class="pr-best">★ Bester Preis in deiner Nähe</span>'
        else:
            label = '<span class="pr-type">Angebot in deiner Nähe</span>'
        saving = (
            f'<div class="pr-save">Du sparst bis zu <em>{euro(diff)}</em> gegenüber dem teuersten Markt für diese Packung.</div>'
            if diff
            else ""
        )
        st.html(f"""
        <section class="pr-card {"fertig" if fertig else "offen"}">
          <div class="pr-row">{label}{shop_badge(a["markt"])}</div>
          <div class="pr-row"><div class="pr-product"><b>{escape(a["produkt"])}</b><small>{escape(a["menge"])}</small></div>
          <strong>{euro(a["preis_cent"])}</strong></div>
          {saving}
          {beauty_links(a.get("mode_query", a["produkt"]), a["markt"]) if a.get("gruppe") in BEAUTY else ""}
          {fashion_links(a["markt"], search_anchor(a["markt"], a.get("mode_query", a["produkt"]))) if a.get("gruppe") in MODE_ITEMS and a["markt"] in FASHION_RULES else ""}
          <div>📍 {dist} km · {escape(shop_street(a["markt"], a["strasse"], a["lat"], a["lon"]))}, {escape(a["plz"])}</div>
          <small>{art} · bis {bis:%d.%m.%Y} {escape(a["kategorie"] or "")}{quelle}</small>
          <small>{escape(a["hinweis"])}</small>
        </section>""")
        if a.get("gruppe") in MODE_ITEMS:
            st.caption(
                "Kleidung, Schuhe & Mode · Verfügbarkeit je Größe und Filiale prüfen."
            )
        elif a.get("tee_beutel"):
            st.caption(
                f"{a['grund'] * 100:.2f} ct/Beutel".replace(".", ",") + " · Getränke"
            )
        elif a.get("grund") is not None:
            st.caption(
                f"{rate_label(a)}/{PRODUCTS[a['gruppe']][1]} · {PRODUCTS[a['gruppe']][0]}"
            )
        elif a.get("gruppe"):
            st.caption("Kein verlässlicher Grundpreis aus der Mengenangabe ableitbar.")
        if a.get("warnung"):
            st.warning(a["warnung"])
        if key:
            st.checkbox("Im Einkaufswagen / erledigt", key=key)
        st.html(f"""<div class="wege">
          <a href="{route(start, a, "transit")}" target="_blank" rel="noopener noreferrer">
            🚆 Bus &amp; Bahn</a>
          <a href="{route(start, a, "walking")}" target="_blank" rel="noopener noreferrer">
            📍 Fuß / Auto</a></div>""")
        st.html(uber_offer(a))


def naechste(start, city=None):
    auswahl = {}
    for markt, strasse, plz, lat, lon in st.session_state.get("filialen", FILIALEN):
        km = haversine(start, (lat, lon))
        town = town_from((markt, strasse, plz))
        if km > RADIUS or (
            city is not None
            and (not city or (town and city_key(town) != city_key(city)))
        ):
            continue
        if markt not in auswahl or km < auswahl[markt][0]:
            auswahl[markt] = (km, (strasse, plz, lat, lon))
    return auswahl


def zuordnen(row, start, auswahl):
    a = dict(row)
    a["hinweis"] = ""
    if a["filiale"]:
        ziel = json.loads(a["filiale"])
        km = haversine(start, ziel[2:])
        if a["region"] == "koeln" and re.fullmatch(r"50[0-9]{3}|51[0-9]{3}", ziel[1]):
            ziel[1] += " Köln"
    else:
        km, ziel = auswahl[a["markt"]]
        if a["art"] not in ("Beispiel", "Bestand"):
            a["hinweis"] = "Regionalangebot · Preis für diese Filiale nicht bestätigt."

    a["strasse"], a["plz"], a["lat"], a["lon"] = ziel
    a["strasse"] = display_address(a["strasse"])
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


def standard_key(query):
    name = normal(MENGE.sub(" ", query))
    if name in ("coca cola", "cocacola"):
        return "Coca-Cola"
    if re.fullmatch(
        r"(?:wermut )?martini(?: bianco| rosso| rosato| extra dry| fiero| wermut)?",
        name,
    ):
        return "Martini"
    return None


def standard_rows(start, stores, prices):
    nearest = {}
    for chain, street, city, lat, lon in stores:
        if chain not in prices:
            continue
        distance = haversine(start, (lat, lon))
        if not distance <= RADIUS:
            continue
        # Eine generische ALDI-Filiale und Nord/Süd nicht dreifach listen.
        group = "ALDI" if chain in ("ALDI", "ALDI NORD", "ALDI SÜD") else chain
        row = (prices[chain], distance, chain, street, city, lat, lon)
        if group not in nearest or row[1:] < nearest[group][1:]:
            nearest[group] = row
    return sorted(nearest.values())


def nf_description(chain, title):
    entry = STANDARD_PREISE[title]
    brand = entry["marken"][chain]
    if title in MODE_ITEMS:
        return f"{title} · {entry['menge']} · {brand}"
    if chain in entry["vergleich"]:
        return (
            f"{title} · {entry['menge']} · Branchenvergleich · Markenbeispiel {brand}"
        )
    if title in ("Batterien AA", "Batterien AAA"):
        return f"{brand} {title} 4er"
    return f"{brand} {title} · {entry['menge']}"


def standard_cards(
    start, title, size, prices, *, direct=False, nonfood=False, search_term=None
):
    rows = standard_rows(start, st.session_state.get("filialen", FILIALEN), prices)
    if not rows:
        return False
    if title in MODE_ITEMS:
        if direct:
            st.caption(
                "Standardmarke / Richtpreis – kein bestätigter Aktionspreis für den Artikel"
            )
    elif not nonfood or direct:
        st.caption("Eigenmarke / Standardpreis – aktuell kein Sonderangebot")
    label = f"{title} · {size} · {len(rows)} Kette" + ("n" if len(rows) != 1 else "")
    if title in MODE_ITEMS and search_term and not direct:
        label += f" · ab ca. {euro(rows[0][0])}"
    if direct:
        st.write(label)
        panel = st.container()
    else:
        panel = st.expander(label, on_change="rerun", key="standard_" + title)
        if not panel.open:
            return True
    with panel:
        hint = "Nächste Filiale je Kette · nach Preis und Entfernung sortiert. Modellpreise und Markenbeispiele, vor Ort nicht bestätigt."
        if nonfood and STANDARD_PREISE[title]["vergleich"]:
            hint += " Branchenvergleiche beruhen auf dem Median der Richtpreise und sagen nichts über das Sortiment aus."
        st.caption(hint)
        html = []
        for cents, distance, chain, street, city, y, x in rows:
            url = route(start, dict(lat=y, lon=x), "walking")
            km = f"{distance:.2f}".replace(".", ",")
            product = nf_description(chain, title) if nonfood else f"{title} · {size}"
            if title in MODE_ITEMS and search_term:
                search = "".join(
                    f"<div>{search_anchor(chain, term)} · {escape(term)}</div>"
                    for term in search_term
                    if chain not in SNEAKER_SHOPS or sports_search(term)
                )
            else:
                term = search_term or (
                    title if title in MODE_ITEMS or not nonfood else None
                )
                search = search_anchor(chain, term) if term else ""
            if title in MODE_ITEMS:
                search = fashion_links(chain, search)
            html.append(
                f'<section class="pr-card pr-standard"><div class="pr-row">{shop_badge(chain)}<strong>{euro(cents)}</strong></div>'
                f"<b>{escape(product)}</b>{search}"
                f"<small>📍 {km} km · {escape(shop_street(chain, street, y, x))}{escape(', ' + city) if city else ''}</small>"
                f'<div class="pr-travel"><a class="pr-walk" href="{url}" target="_blank" rel="noopener noreferrer">Fußweg</a>'
                f"{uber_button(chain, street, y, x)}</div></section>"
            )
        st.html("".join(html))
    return True


def passt(wort, a):
    if (items := nf_targets(wort)) and items <= BEAUTY.keys():
        return beauty_match(wort, a["produkt"])
    # Auch gespeicherte Prospekte müssen zum Sortiment des Händlers passen.
    if "markt" in a.keys() and sports_shop(a["markt"]):
        if not sports_search(wort) or nf_item(a["produkt"]) not in SPORTS_RANGE:
            return False
    if mode_targets(wort):
        return nf_match(wort, a["produkt"])
    if (answer := pantry_match(wort, a["produkt"], a["menge"])) is not None:
        return answer
    match = nf_match(
        wort, a["produkt"], a.get("kategorie") if isinstance(a, dict) else ""
    )
    if match is not None:
        return match
    name = a["produkt"]
    text = name + " " + a["menge"]
    key = normal(wort)
    if standard_key(wort) == "Martini":
        if not martini_name(name):
            return False
        variant = (
            normal(MENGE.sub(" ", wort))
            .replace("martini", "")
            .replace("wermut", "")
            .strip()
        )
        size = basis(wort)
        return (not variant or has(normal(name), variant)) and (
            not size or size == (basis(a["menge"]) or basis(name))
        )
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


# Nur beim Anklicken wird der einzelne Suchbegriff an die externe Seite übergeben.
STORE_SEARCH = {
    "REWE": ("https://www.rewe.de/suche/uebersicht", "searchTerm"),
    "dm": ("https://www.dm.de/search", "query"),
    "Rossmann": ("https://www.rossmann.de/de/search/", "text"),
    "Lidl": ("https://www.lidl.de/q/search", "q"),
    "Kaufland": ("https://www.kaufland.de/s/", "search_value"),
}


def store_search(chain, query):
    if chain in FASHION_RULES:
        return "https://www.google.de/search?" + urlencode(
            {
                "tbm": "shop",
                "hl": "de",
                "gl": "de",
                "q": f"{query.strip()} {chain.strip()}",
            }
        )
    if chain in STORE_SEARCH:
        url, param = STORE_SEARCH[chain]
        return url + "?" + urlencode({param: query})
    return "https://www.google.de/search?" + urlencode(
        {"q": f"{query.strip()} {chain.strip()}"}
    )


def search_anchor(chain, query):
    if chain in FASHION_RULES:
        label = "Google Shopping · " + chain
    elif chain in STORE_SEARCH:
        label = "Bei " + chain + " suchen"
    else:
        label = "Websuche · " + chain
    return f'<a href="{escape(store_search(chain, query))}" target="_blank" rel="noopener noreferrer nofollow">{escape(label)} ↗</a>'


# Vergleichsgruppen für Artikel ohne eigenen Datensatz. Hier wird weder ein
# Filialpreis erzeugt noch ein neuer Artikel in die gemeinsame Datenbank geschrieben.
SIMILAR_FOODS = (
    (
        r"\b\w*(?:shampoo|seife|duschgel|creme|lotion|balsam|zahnpasta|zahncreme|deo|deodorant|spuelung|pflege|conditioner|sonnenmilch|zahnseide)\b",
        "Körperpflege",
    ),
    (
        r"\b\w*(?:reiniger|waschmittel|spuelmittel|putzmittel|putztuch|entkalker|spueltabs)\b",
        "Reinigung",
    ),
    (r"\b\w*(?:samen|saat|saaten|kerne|kern|schalen|leinsaat|sesam|mohn)\b", "Saaten"),
    (r"\b\w*(?:nuss|nuesse|mandeln|pistazien|cashews|nussmix)\b", "Nüsse"),
    (
        r"\b\w*(?:zucker|mehl|staerke|hefe|backmittel|backpulver|streusel|gelatine|kakao|aroma|sirup|sauerteig|backmischung|glasur|marzipan|agar|pektin)\b",
        "Backzutaten",
    ),
    (
        r"\b\w*(?:gewuerz|gewuerze|gewuerzmischung|masala|pulver|pfeffer|zimt|kuemmel|kraeuter|salz|chili|kardamom|cardamom|anis|safran|sumach|sumak|bockshornklee|piment|galgant|dill|majoran|estragon|kerbel|salbei|bohnenkraut|koriander|fenchel|chilli|zaatar|vanille|nelken|edelsuess)\b",
        "Gewürze",
    ),
    (r"\b\w*(?:oel|essig|sauce|sosse|saft|milch|drink|sirup)\b", "Flüssiger Vorrat"),
    (
        r"\b\w*(?:fruechte|beeren|gemuese|obst|salat|wurst|kaese|fleisch|filet|fisch|steak|quark|joghurt|tofu|tempeh|schinken|pilze|butter|eier)\b",
        "Frischeartikel",
    ),
    (
        r"\b\w*(?:flocken|getreide|graupen|weizen|griess|bohnen|erbsen|linsen|reis|nudeln|pasta|hirse|amaranth|amaranthpops|muesli|bulgur|cerealien|dinkel|brot|cracker|paste|mus|konserve)\b",
        "Vorratsartikel",
    ),
)
# Modellspannen pro Vergleichspackung, keine behauptete Größe des gesuchten Artikels.
RANGE_EXAMPLES = {
    "Saaten": (
        "Sesam",
        "Leinsamen",
        "Chiasamen",
        "Sonnenblumenkerne",
        "Kürbiskerne",
        "Hanfsamen",
    ),
    "Nüsse": ("Mandeln", "Walnüsse", "Haselnüsse", "Cashewkerne", "Pistazien"),
    "Gewürze": (
        "Zimt",
        "Kurkuma",
        "Paprikapulver",
        "Kreuzkümmel",
        "Pfeffer",
        "Muskatnuss",
    ),
    "Backzutaten": (
        "Backpulver",
        "Vanillezucker",
        "Trockenhefe",
        "Speisestärke",
        "Rohrzucker",
        "Dinkelmehl",
    ),
    "Flüssiger Vorrat": ("Kokosmilch", "Apfelessig", "Sojasauce", "Sesamöl"),
    "Vorratsartikel": (
        "Couscous",
        "Kichererbsen",
        "Quinoa",
        "Tomatenmark",
        "Bulgur",
        "Hirse",
    ),
    "Alltagsartikel": (
        "Sesam",
        "Kichererbsen",
        "Quinoa",
        "Pfeffer",
        "Mandeln",
        "Backpulver",
    ),
}
# Vergleichspreise pro handelsüblicher Packung in Cent, nach FOOD_CHANNELS.
OTHER_RANGES = {
    "Körperpflege": ((129, 499), (99, 399), (95, 495), None),
    "Reinigung": ((129, 449), (99, 399), (95, 395), None),
    "Frischeartikel": ((129, 499), (99, 449), None, (189, 599)),
}


def similar_group(query):
    if mode_targets(query):
        return "Mode"
    key, core, attrs = food_words(query)
    if item := pantry_product(query):
        return PANTRY[item]
    for pattern, group in SIMILAR_FOODS:
        if re.search(pattern, key):
            return group
    if "gemahlen" in attrs:
        return "Gewürze"
    if attrs & {"ungeschält", "geschält", "geröstet", "geschrotet"}:
        return "Saaten"
    return "Alltagsartikel"


def model_ranges(query):
    group = similar_group(query)
    if group == "Mode":
        by_chain = {}
        for item in mode_targets(query):
            for chain, cents in mode_prices(item, query).items():
                by_chain.setdefault(chain, []).append(cents)
        return group, {
            chain: (min(values), max(values)) for chain, values in by_chain.items()
        }
    if group in OTHER_RANGES:
        return group, {
            c: span
            for chains, span in zip(FOOD_CHANNELS, OTHER_RANGES[group])
            if span
            for c in chains
        }
    prices = {}
    for choices in FOOD_CHANNELS:
        for c in choices:
            refs = [
                STANDARD_PREISE[k]["cent"][c]
                for k in RANGE_EXAMPLES[group]
                if c in STANDARD_PREISE[k]["cent"]
            ]
            if refs:
                prices[c] = (min(refs), max(refs))
    return group, prices


def nearby_estimates(start, query, item, choices):
    if item:
        group = PANTRY[item]
        size = pack_title(item)
        # Zuerst lokale, ggf. manuell gepflegte SQLite-Werte verwenden.
        rates = {c: rate for rate, c, *_ in reversed(choices.get(item, ())) if c != "*"}
        prices = {c: pack_cents(item, rate) for c, rate in rates.items()}
    else:
        group, spans = model_ranges(query)
        prices = {c: lo for c, (lo, hi) in spans.items()}
    rows = standard_rows(start, st.session_state.get("filialen", []), prices)
    if not rows:
        possible = STANDARD_PREISE[item]["cent"] if item else prices
        links = [
            search_anchor(c, query)
            for c in ("REWE", "dm", "Rossmann", "Lidl")
            if c in possible
        ]
        low, high = (
            (min(possible.values()), max(possible.values()))
            if item
            else (
                min(lo for lo, _ in spans.values()),
                max(hi for _, hi in spans.values()),
            )
        )
        unit = pack_title(item) if item else "Vergleichspackung"
        st.caption(
            f"Keine passende Filiale in den geladenen 5-km-Daten. Überregionaler Richtwert für {group} · {euro(low)} – {euro(high)} je {unit}."
        )
        st.html(" · ".join(links))
        return
    if item:
        st.caption(f"{group} · Richtpreis für {item} · {size}")
        if food_words(query)[2] - (
            {"geröstet"} if item == "Gerösteter Sesam" else set()
        ) or (basis(query) and basis(query) != basis(size)):
            st.caption(
                "Vergleich mit der Standardpackung. Die angefragte Variante oder Packungsgröße kann abweichen."
            )
    else:
        st.caption(
            f"Kein eigener Katalogpreis. Die Preisspanne bezieht sich auf ähnliche Artikel der Gruppe „{group}“ pro Packung."
        )
        if group in RANGE_EXAMPLES:
            st.caption("Vergleichsartikel · " + ", ".join(RANGE_EXAMPLES[group]))
    cards = []
    for cent, dist, chain, street, town, y, x in rows:
        if item:
            price = "ca. " + euro(cent)
            subtitle = size + " · " + unit_label(rates[chain], PRODUCTS[item][1])
        else:
            lo, hi = spans[chain]
            price = euro(lo) + " – " + euro(hi)
            subtitle = f"Richtspanne · {group} pro Packung"
        km = f"{dist:.2f}".replace(".", ",")
        url = route(start, dict(lat=y, lon=x), "walking")
        cards.append(
            f'<section class="pr-card pr-standard"><div class="pr-row">{shop_badge(chain)}<strong>{escape(price)}</strong></div>'
            f"<small>{escape(subtitle)}</small>"
            f"<small>📍 {km} km · {escape(shop_street(chain, street, y, x))}{escape(', ' + town) if town else ''}</small>"
            f"<div>{search_anchor(chain, query)}</div>"
            f'<div class="pr-travel"><a class="pr-walk" href="{url}" target="_blank" rel="noopener noreferrer">Fußweg</a>'
            f"{uber_button(chain, street, y, x)}</div></section>"
        )
    st.html("".join(cards))


def estimated_products(start, requests_by_product, choices):
    if not requests_by_product:
        return
    st.subheader("Richtpreise und Händlersuche")
    st.caption(
        "Nächste Filiale je Kette im 5-km-Umkreis. Die Richtwerte sind keine bestätigten Filialpreise. Sie zählen nicht zur Einkaufssumme. Bitte prüfe das Sortiment über den Suchlink."
    )
    for i, (query, item) in enumerate(requests_by_product):
        if len(requests_by_product) > 3:
            if item:
                cents = [
                    pack_cents(item, rate)
                    for rate, c, *_ in choices.get(item, ())
                    if c != "*"
                ]
                label = f"{query} · {pack_title(item)}" + (
                    f" · ab ca. {euro(min(cents))}" if cents else ""
                )
            else:
                group, spans = model_ranges(query)
                label = f"{query} · {group}"
            # Der Expander interpretiert Markdown. Nutzereingaben bleiben Klartext.
            safe = re.sub(r"([\\`*_{}\[\]()<>#|!~])", r"\\\1", label)
            with st.expander(safe, key=f"pantry_{i}", on_change="rerun") as panel:
                if panel.open:
                    nearby_estimates(start, query, item, choices)
        else:
            st.html(f'<b class="pr-title">{escape(query)}</b>')
            nearby_estimates(start, query, item, choices)


def beauty_links(term, chain):
    shop = "https://www.google.de/search?" + urlencode(
        {"tbm": "shop", "hl": "de", "gl": "de", "q": term + " " + chain}
    )
    url = BEAUTY_LINKS.get(chain) or (
        "https://www.google.de/search?" + urlencode({"q": chain + " Angebote Coupons"})
    )
    return (
        f'<div class="sale-actions"><a href="{escape(shop)}" target="_blank" rel="noopener noreferrer">Google Shopping · {escape(chain)} ↗</a>'
        f'<a class="sale-link" href="{escape(url)}" target="_blank" rel="noopener noreferrer">Aktuelle Angebote &amp; Coupons bei {escape(chain)} ↗</a></div>'
    )


def beauty_fallback(start, term, item, excluded):
    entry = STANDARD_PREISE[item]
    stores = st.session_state.get("filialen", [])
    rows = standard_rows(start, stores, entry["cent"])
    cards = []
    for cent, d, chain, street, town, y, x in rows:
        if chain in excluded:
            continue
        brand = entry["marken"].get(chain, "Sortimentsvergleich")
        label = "Eigenmarke" if brand != "Sortimentsvergleich" else "Standardpreis"
        size = entry["menge"]
        rate = basis(size)
        unit = " · " + unit_label(cent / 100 / rate[0], rate[1]) if rate else ""
        distance = f"{d:.2f}".replace(".", ",")
        address = ", ".join(filter(None, [shop_street(chain, street, y, x), town]))
        link = route(start, dict(lat=y, lon=x), "walking")
        cards.append(
            f'<section class="pr-card pr-standard"><div class="pr-row">{shop_badge(chain)}<strong>ca. {euro(cent)}</strong></div>'
            f"<b>{escape(brand)} · {escape(item)}</b><small>{label} · Richtpreis · {escape(size + unit)}</small>"
            f"<small>📍 {distance} km · {escape(address)}</small>{beauty_links(term, chain)}"
            f'<div class="pr-travel"><a class="pr-walk" href="{link}" target="_blank" rel="noopener noreferrer">Fußweg</a>{uber_button(chain, street, y, x)}</div></section>'
        )
    if cards:
        st.html("".join(cards))
    if not rows:
        st.caption(
            "Keine passende Filiale in den geladenen Umkreisdaten. Überregionale Richtpreise und Onlinesuche"
        )
        for chain, cent in entry["cent"].items():
            st.html(
                f"<b>{escape(chain)} · {escape(entry['marken'].get(chain, item))} · {euro(cent)} für {escape(entry['menge'])}</b>"
                + beauty_links(term, chain)
            )
    elif "Flaconi" in entry["cent"] and not any(row[2] == "Flaconi" for row in rows):
        st.caption("Flaconi · Online-Suche ohne lokale Filialzuordnung")
        st.html(beauty_links(term, "Flaconi"))


def show_beauty(start, requests):
    if not requests:
        return
    st.subheader("Drogerie & Parfümerie")
    st.caption(
        "Nächste Filiale je Kette ohne passendes Aktionsangebot. Eigenmarken und Vergleichspreise sind Beispiele für die Produktgruppe. Bestand und Preis vor Ort bitte prüfen. Richtwerte zählen nicht zur Summe."
    )
    for i, ((term, item), excluded) in enumerate(requests.items()):
        if len(requests) > 2:
            with st.expander(
                f"{item} · {STANDARD_PREISE[item]['menge']}",
                key=f"care_{i}",
                on_change="rerun",
            ) as panel:
                if panel.open:
                    beauty_fallback(start, term, item, excluded)
        else:
            st.text(term)
            beauty_fallback(start, term, item, excluded)


def mode_flyers(db, heute, start, filterwahl, queries):
    if filterwahl == "Nur PDF":
        return
    city = st.session_state.city
    nearby_chains = naechste(start, city)
    links = []
    for chain, title, begin, end, url in meta(db, city_key(city) + ":mode_flyers", []):
        if sports_shop(chain) and not any(sports_search(q) for q in queries):
            continue
        if chain in nearby_chains and begin <= heute.isoformat() <= end:
            until = date.fromisoformat(end)
            links.append(
                f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{escape(chain)} · {escape(title)} · bis {until:%d.%m.%Y}</a>'
            )
    if links:
        st.caption(
            "Regionale Modeprospekte · allgemeine Aktionen ohne bestätigten Einzelpreis für deine Suche"
        )
        st.html("<br>".join(links))


def local_fashion(start, queries):
    allow_sports = any(sports_search(q) for q in queries)
    shops = sorted(
        (haversine(start, (y, x)), name, street, town, y, x)
        for name, street, town, y, x in st.session_state.get("filialen", [])
        if name not in MARKETS
        and name != LOCAL_MODE
        and not sneaker_chain(name)
        and (allow_sports or not sports_shop(name))
    )
    cards = []
    for distance, name, street, town, y, x in shops[:8]:
        if distance > RADIUS:
            break
        url = route(start, dict(lat=y, lon=x), "walking")
        km = f"{distance:.2f}".replace(".", ",")
        cards.append(
            f'<section class="pr-card pr-standard"><b>{escape(name)}</b>'
            f"<small>📍 {km} km · {escape(display_address(street))}{escape(', ' + town) if town else ''}</small>"
            f'<div class="pr-travel"><a class="pr-walk" href="{url}" target="_blank" rel="noopener noreferrer">Fußweg</a>'
            f"{uber_button(name, street, y, x)}</div></section>"
        )
    if cards:
        st.subheader("Mode vor Ort")
        st.caption(
            "Lokale Boutique / Modegeschäft in deiner Nähe – individuelles Sortiment vor Ort"
        )
        st.html("".join(cards))


# Preisradar 3.0 – alle persönlichen Eingaben bleiben in der Streamlit-Sitzung.
from itertools import combinations, permutations
from typing import NamedTuple
from decimal import Decimal, ROUND_HALF_UP


def cents3(value):
    return int(Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


# Beispielpreise in Cent, Mengen in ml bzw. Waschladungen.
PAIRS3 = [
    (
        "dior sauvage|sauvage",
        "Eau de Toilette",
        "Dior Sauvage EdT",
        7990,
        60,
        "La Rive Extreme Story",
        895,
        75,
        "frisch und würzig",
    ),
    (
        "la vie est belle",
        "Eau de Parfum",
        "Lancôme La Vie Est Belle",
        7990,
        50,
        "La Rive Queen of Life",
        895,
        75,
        "süß und blumig",
    ),
    (
        "baccarat rouge|baccarat 540",
        "Eau de Parfum",
        "Baccarat Rouge 540",
        26500,
        70,
        "Zara Red Temptation",
        2295,
        80,
        "Amber und warme Hölzer",
    ),
    (
        "angels share|angel s share",
        "Eau de Parfum",
        "Kilian Angels’ Share",
        22500,
        50,
        "Lattafa Khamrah",
        3490,
        100,
        "süß und würzig",
    ),
    (
        "black opium",
        "Eau de Parfum",
        "YSL Black Opium",
        7990,
        50,
        "Zara Gardenia",
        1795,
        90,
        "süß mit Kaffeenoten",
    ),
    (
        "nivea soft",
        "Gesichtscreme",
        "NIVEA Soft",
        395,
        200,
        "Balea Soft Creme",
        175,
        250,
        "Feuchtigkeitspflege",
    ),
    (
        "hydro boost",
        "Gesichtscreme",
        "Neutrogena Hydro Boost",
        1095,
        50,
        "ISANA Hydro Booster",
        395,
        50,
        "Feuchtigkeitspflege mit Hyaluron",
    ),
    (
        "l oreal revitalift|revitalift",
        "Gesichtsserum",
        "L’Oréal Revitalift Hyaluron Serum",
        1695,
        30,
        "Balea Beauty Expert Hyaluron Serum",
        595,
        30,
        "Hyaluronpflege",
    ),
    (
        "dove duschgel",
        "Duschgel",
        "Dove Duschgel",
        225,
        250,
        "AVEO Duschgel",
        75,
        250,
        "Duschpflege",
    ),
    (
        "weleda gesichtscreme",
        "Gesichtscreme",
        "Weleda Gesichtscreme",
        1095,
        30,
        "alverde Gesichtscreme",
        345,
        50,
        "Naturkosmetik",
    ),
    (
        "persil waschmittel|persil",
        "Waschmittel",
        "Persil Waschmittel",
        695,
        20,
        "Denkmit Vollwaschmittel",
        365,
        20,
        "Vollwäsche",
    ),
    (
        "elvital",
        "Shampoo",
        "L’Oréal Elvital Shampoo",
        345,
        250,
        "Balea Shampoo",
        85,
        300,
        "Haarwäsche",
    ),
]


def pair3(q):
    return next(
        (p for p in PAIRS3 if any(has(normal(q), a) for a in p[0].split("|"))), None
    )


def twins3(terms, live, shops):
    pairs = {}
    for q in terms:
        p = pair3(q)
        if p:
            pairs[p[2]] = p
        kinds = nf_targets(q)
        if not kinds or not kinds <= BEAUTY.keys():
            continue
        for a, _ in live:
            if not beauty_match(q, a["produkt"]):
                continue
            p = pair3(a["produkt"])
            if p:
                pairs[p[2]] = p
                continue
            k = nf_item(a["produkt"])
            r = STANDARD_PREISE[k]
            options = [
                (price, r["marken"][c], c)
                for c, price in r["cent"].items()
                if c in shops
                and c in r["marken"]
                and r["marken"][c] != "Sortimentsvergleich"
            ]
            v = basis(a["menge"])
            w = basis(r["menge"])
            if (
                options
                and v
                and w
                and v[1] == w[1] == "l"
                and not any(has(normal(a["produkt"]), normal(b)) for _, b, _ in options)
            ):
                price, b, c = min(options)
                pairs[a["produkt"]] = (
                    "",
                    k,
                    a["produkt"],
                    a["preis_cent"],
                    round(v[0] * 1000),
                    b + " " + k + " · " + c,
                    price,
                    round(w[0] * 1000),
                    "gleiche Produktgruppe",
                )
        if len(kinds) == 1 and not pair3(q):
            for p in PAIRS3:
                if p[1] in kinds and normal(q) == normal(p[1]):
                    pairs.setdefault(p[2], p)
    custom = []
    for q in terms:
        kinds = nf_targets(q)
        if len(kinds) != 1 or not kinds <= BEAUTY.keys() or pair3(q):
            continue
        k = next(iter(kinds))
        if normal(q) in {normal(a) for a in NF_TERMS[k]}:
            continue
        entry = STANDARD_PREISE[k]
        amount = basis(entry["menge"])
        if not amount or amount[1] != "l":
            continue
        local = [
            (cost, c)
            for c, cost in entry["cent"].items()
            if c in shops
            and entry["marken"].get(c) not in (None, "Sortimentsvergleich")
        ]
        if local:
            price, c = min(local)
            custom.append(
                (
                    q,
                    k,
                    entry["marken"][c] + " " + k + " · " + c,
                    price,
                    round(amount[0] * 1000),
                )
            )
    if not pairs and not custom:
        return
    with st.expander(
        "Original vs. Cleverer Zwilling",
        expanded=len(pairs) == 1,
        icon=":material/compare_arrows:",
    ):
        st.caption(
            "Beispielpreise, sofern kein lokales Angebot angegeben ist. Ähnliche Duftrichtung oder Anwendung. Zusammensetzung, Wirkung und Verfügbarkeit können abweichen. INCI und Verträglichkeit prüfen."
        )
        for q, k, other, cost, m in custom:
            st.text(q + " ↔ " + other)
            orig = st.number_input(
                "Originalpreis (€)", min_value=0.01, value=None, key="orig3" + q
            )
            vol = st.number_input("Originalmenge (ml)", 1, 10000, m, key="vol3" + q)
            if orig is not None:
                pairs[q] = (
                    "",
                    k,
                    q,
                    cents3(orig * 100),
                    vol,
                    other,
                    cost,
                    m,
                    "gleiche Produktgruppe",
                )
        for alias, k, name, price, n, other, cost, m, why in pairs.values():
            unit = "WL" if k == "Waschmittel" else "ml"

            def source(label, price, n, first):
                hits = []
                for a, d in live:
                    match = pair3(a["produkt"]) if first and alias else None
                    if not (
                        match
                        and match[2] == name
                        or normal(label.split(" · ")[0]) == normal(a["produkt"])
                    ):
                        continue
                    if nf_item(a["produkt"]) not in (k, None, "Parfüm"):
                        continue
                    if (
                        first
                        and alias
                        and not alias.startswith(
                            ("dior", "la vie", "black opium", "angels", "baccarat")
                        )
                        and normal(name) != normal(a["produkt"])
                    ):
                        continue
                    if unit == "ml" and basis(a["menge"]) == (n / 1000, "l"):
                        hits.append((a["preis_cent"], a["markt"]))
                return min(hits) if hits else (price, "Richtwert")

            if any(name == x[0] for x in custom) and st.session_state.get(
                "orig3" + name
            ):
                src = "Eingabe"
            else:
                price, src = source(name, price, n, True)
            cost, dst = source(other, cost, m, False)
            equal = Decimal(cost) * n / m
            diff = Decimal(price) - equal
            pct = (100 * abs(diff) / price).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )

            def tile(title, product, amount, p, origin):
                link = "https://www.google.de/search?" + urlencode(
                    {"tbm": "shop", "q": product}
                )
                return f'<div style="min-width:0"><small>{title}</small><br><a href="{escape(link)}" target="_blank" rel="noopener noreferrer">{escape(product)}</a><br><b>{euro(p)}</b><br><small>{amount} {unit} · {escape(origin)}</small></div>'

            st.html(
                f"""<section class="pr-card"><div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">{tile("Original", name, n, price, src)}{tile("Cleverer Zwilling", other, m, cost, dst)}</div><div class="pr-save">{"Ersparnis" if diff >= 0 else "Mehrkosten"} für {n} {unit} · {euro(cents3(abs(diff)))} ({str(pct).replace(".", ",")} %)</div><small>{why} · Vergleich auf gleiche Menge umgerechnet</small></section>"""
            )


class Pick3(NamedTuple):
    shop: tuple
    title: str
    size: str
    price: int
    source: str
    count: int = 1

    @property
    def total(self):
        return self.price * self.count


def aisle3(q):
    if mode_targets(q):
        return 4
    if nf_targets(q) & BEAUTY.keys():
        return 2
    k = category(q)
    if (
        fresh_targets(q)
        or k in PRODUCTS
        and PRODUCTS[k][0].startswith(
            ("Obst", "Molkerei", "Fleisch", "Backwaren", "Tiefkühl")
        )
    ):
        return 0
    return 3 if nf_targets(q) else 1


AISLES3 = ["Frische", "Vorrat & Getränke", "Drogerie", "Haushalt", "Mode"]


def picks3(q, live, shops, choices, packs, fresh):
    items = nf_targets(q) or targets(q)
    if len(items) > 1 and normal(q) != "gouda":
        return []
    k = "Gouda jung" if normal(q) == "gouda" else next(iter(items), category(q))
    out = []
    for a, d in live:
        if passt(q, a):
            out.append(
                Pick3(
                    (a["markt"], a["strasse"], a["lat"], a["lon"]),
                    a["produkt"],
                    a["menge"],
                    a["preis_cent"],
                    "Vor Ort" if a["art"] == "Vor Ort" else "Angebot",
                )
            )
    if k in BEAUTY and (
        pair3(q)
        or not any(normal(MENGE.sub(" ", q)) == normal(alias) for alias in NF_TERMS[k])
    ):
        return out

    def ref(c, z, title, size, cost):
        if z and cost > 0:
            out.append(
                Pick3(
                    (c, display_address(z[0]), z[2], z[3]),
                    title,
                    size,
                    cost,
                    "Richtwert",
                )
            )

    key = standard_key(q) or k
    if key in STANDARD_PREISE:
        r = STANDARD_PREISE[key]
        prices = mode_prices(key, q) if key in MODE_ITEMS else r["cent"]
        for c, p in prices.items():
            if c in shops:
                ref(c, shops[c][1], key, r["menge"], p)
    elif k in packs:
        for p, d, c, b, z, *_ in packs[k]:
            ref(c, z, k, "1 l" if k == "Eistee" else "25 Beutel", p)
    elif k in fresh:
        for _, d, c, kind, b, g, p, z in fresh[k]:
            ref(c, z, k, f"{g} g", p)
    elif k in choices:
        for rate, c, b, d, z, *_ in choices[k]:
            ref(c, z, k, SIZES[k][0], pack_cents(k, rate))
    amount = basis(q)
    return [p for p in out if not amount or basis(p.size) == amount]


# Rezeptmengen für zwei Personen in g, ml oder Stück.
MENU3 = [
    (
        "Tomatenpasta",
        dict(Nudeln=200, Tomaten=350, Zwiebeln=70, Rapsöl=15),
        "Nudeln nach Packungsangabe garen. Zwiebel würfeln und in Öl glasig braten. Tomaten klein schneiden, zugeben und 10 Minuten einkochen. Mit den Nudeln mischen.",
    ),
    (
        "Bauernfrühstück",
        dict(Kartoffeln=500, Eier=4, Zwiebeln=80, Rapsöl=15),
        "Kartoffeln 20 Minuten garen, abkühlen lassen und in Scheiben schneiden. Mit gewürfelter Zwiebel in Öl goldbraun braten. Eier verquirlen und in der Pfanne vollständig stocken lassen.",
    ),
    (
        "Möhrenreis mit Ei",
        dict(Reis=160, Möhren=250, Eier=2, Rapsöl=15),
        "Reis nach Packungsangabe kochen. Geraspelte Möhren in Öl 5 Minuten braten, Reis unterheben. Verquirlte Eier dazugeben und unter Rühren durchgaren.",
    ),
    (
        "Apfelpfannkuchen",
        dict(Äpfel=250, Mehl=150, Milch=250, Eier=2, Rapsöl=15),
        "Mehl, Milch und Eier glatt rühren. Äpfel entkernen, reiben und unterheben. Vier kleine Pfannkuchen in Öl bei mittlerer Hitze beidseitig durchbacken.",
    ),
    (
        "Bananenporridge",
        dict(Bananen=240, Haferflocken=120, Milch=400),
        "Haferflocken mit Milch unter Rühren 5 Minuten köcheln. Eine Banane zerdrücken und einrühren. Restliche Banane in Scheiben darauf verteilen.",
    ),
    (
        "Ofenkartoffeln mit Quark",
        dict(Kartoffeln=600, Quark=250, Zwiebeln=50, Rapsöl=15),
        "Kartoffeln waschen, in Spalten schneiden und mit Öl bei 200 °C Ober-/Unterhitze rund 35 Minuten weich backen. Quark mit fein gewürfelter Zwiebel und etwas Wasser verrühren und dazu reichen.",
    ),
    (
        "Tomatenomelett",
        dict(Tomaten=300, Eier=5, Butter=15),
        "Tomaten würfeln und in Butter 4 Minuten dünsten. Eier verquirlen, zugeben und zugedeckt bei kleiner Hitze vollständig stocken lassen.",
    ),
    (
        "Apfelquark mit Hafercrunch",
        dict(Quark=300, Äpfel=250, Haferflocken=80),
        "Haferflocken in der trockenen Pfanne kurz rösten. Äpfel waschen, entkernen und würfeln. Quark mit etwas Wasser cremig rühren und alles schichten.",
    ),
]


def add3(ingredients):
    s = st.session_state
    old = s.get("saved_list", s.zettel)
    lines = [x.strip() for x in old.splitlines() if x.strip()]
    for x in ingredients:
        if normal(x) not in {normal(y) for y in lines}:
            lines.append(x)
    s.zettel = "\n".join(lines)
    use_list()
    jump_to_prices()


def recipes3(live, choices):
    rates = {}
    for k in set().union(*(row[1] for row in MENU3)):
        u = PRODUCTS[k][1]
        data = [
            (price * 100, False, c + " · Richtwert")
            for price, c, *_ in choices.get(k, [])
            if c != "*"
        ]
        if not data:
            data = [
                (p, False, "Kalkulationswert")
                for p in [
                    {
                        "Eier": 32,
                        "Milch": 109,
                        "Butter": 880,
                        "Äpfel": 199,
                        "Mehl": 79,
                        "Quark": 290,
                        "Haferflocken": 158,
                        "Rapsöl": 179,
                        "Reis": 229,
                        "Nudeln": 178,
                        "Kartoffeln": 120,
                        "Tomaten": 298,
                        "Möhren": 119,
                        "Bananen": 129,
                        "Zwiebeln": 120,
                    }[k]
                ]
            ]
        for a, d in live:
            b = basis(a["menge"])
            if a["gruppe"] == k and b and b[1] == u and a["art"] != "Vor Ort":
                data.append(
                    (
                        a["preis_cent"] / b[0],
                        True,
                        a["markt"] + " · Angebot · " + a["produkt"],
                    )
                )
        rates[k] = min(data, key=lambda x: (x[0], not x[1]))
    for name, ingredients, how in MENU3:
        total = hits = 0
        lines = []
        for k, n in ingredients.items():
            price, deal, source = rates[k]
            unit = {"l": "ml", "kg": "g", "Stück": "Stück"}[PRODUCTS[k][1]]
            cost = price * n / (1 if unit == "Stück" else 1000)
            total += cost
            hits += deal
            lines.append(f"{n} {unit} {k} · {euro(cents3(cost))} · {source}")
        yield (-hits, cents3(total / 2), name, ingredients, how, lines)


def kitchen3(live, choices):
    if st.button(
        "Günstige Gerichte aus aktuellen Angeboten",
        icon=":material/skillet:",
        width="stretch",
    ):
        st.session_state.meals3 = not st.session_state.get("meals3", False)
    if not st.session_state.get("meals3"):
        return
    st.caption(
        "Je 2 Portionen · anteiliger Verbrauch ohne Wasser, Gewürze und Energie. Ganze Packungen können mehr kosten. Passende günstigere Aktionen zuerst, fehlende Preise geschätzt."
    )
    for hits, cost, name, ingredients, how, lines in sorted(recipes3(live, choices))[
        :3
    ]:
        with st.expander(f"{name} · {euro(cost)} pro Portion"):
            st.caption(
                f"{-hits} Angebotszutaten"
                if hits
                else "Nur Richtwerte · keine günstigere Aktion zugeordnet"
            )
            st.text("\n".join(lines))
            st.write(how)
            st.button(
                "Zur Einkaufsliste hinzufügen",
                key="cook3" + name,
                on_click=add3,
                args=(ingredients,),
            )


def same3(size):
    return basis(size) or normal(size)


def discounts3(data):
    if not st.toggle("App-Coupons & Kundenkarten einrechnen", key="enable3"):
        return {}
    st.caption(
        "Nur bestätigte Vorteile für berechtigte Artikel auswählen. Rossmann 10 % ist ein Vorschlag. Bei dm den Gegenwert der PAYBACK-Punkte als Prozentwert eintragen. Keine automatische Coupon-Abfrage."
    )
    selected = {}
    programs = {
        "dm": "dm / PAYBACK",
        "Rossmann": "Rossmann",
        "Lidl": "Lidl Plus",
        "Kaufland": "Kaufland Card",
    }
    for c in sorted({p.shop[0] for rows in data.values() for p in rows}):
        name = programs.get(c, "Mode-Sale · " + c if c in FASHION_RULES else c)
        eligible = [q for q, rows in data.items() if any(p.shop[0] == c for p in rows)]
        terms = st.multiselect(name + " · gültig für", eligible, key="valid3" + c)
        if terms:
            value = st.number_input(
                name + " · Vorteil (%)",
                0.0,
                100.0,
                10.0 if c == "Rossmann" else 0.0,
                0.5,
                key="coupon3" + c,
            )
            for q in terms:
                selected[q, c] = value
    return selected


def discounted3(q, p, discounts):
    rate = discounts.get((q, p.shop[0]), 0)
    if not rate:
        return p
    return p._replace(
        price=cents3(Decimal(p.price) * (100 - Decimal(str(rate))) / 100),
        source=p.source + f" · −{rate:g} %",
    )


def shelf3(data, discounts, start):
    if not data:
        return
    q = st.selectbox("Artikel im Laden", list(data), key="item3")
    variants = list(dict.fromkeys(p.size for p in data[q]))
    size = st.selectbox("Vergleichsgröße", variants, key="pack3" + q)
    rows = [
        discounted3(q, p, discounts) for p in data[q] if same3(size) == same3(p.size)
    ]
    chains = sorted({p.shop[0] for p in rows})
    c = st.selectbox("Ich bin bei", ["Anderer Markt"] + chains, key="at3" + q)
    token = str((q, size, c))
    raw = st.number_input(
        "Regalpreis im Laden (€)",
        min_value=0.01,
        value=None,
        step=0.1,
        key="shelf3" + token,
    )
    alt = sorted(
        (p for p in rows if p.shop[0] != c),
        key=lambda p: (p.price, haversine(start, p.shop[2:])),
    )
    best = min(rows, key=lambda p: p.price)
    local = best.price
    label = best.shop[0] + " · " + best.title + " · " + best.source
    if raw is not None:
        local = discounted3(
            q, Pick3((c,), q, size, cents3(raw * 100), "Regal"), discounts
        ).price
        label = c + " · Regalpreis nach Vorteilen"
        if alt:
            p = alt[0]
            text = f"{p.shop[0]} · {p.title} · {p.source} · {euro(p.price)}"
            if local <= p.price:
                st.success("Top im Vergleich · beste Alternative " + text)
            else:
                st.info(f"Bis zu {euro(local - p.price)} günstiger · " + text)
                st.link_button(
                    "Fußweg zur Alternative",
                    route(start, dict(lat=p.shop[2], lon=p.shop[3]), "walking"),
                )
        else:
            st.caption("Kein anderer Händler mit vergleichbarer Größe gefunden.")
    st.write(f"Vor Ort heute · {euro(local)} · {label}")
    st.caption(
        "Gleiche Packungsgröße, ggf. andere Marke. Nur noch nicht im Preis enthaltene Rabatte eintragen."
    )
    online = st.number_input(
        "Onlinepreis für dieselbe Packung (€)",
        min_value=0.01,
        value=None,
        key="online3" + str((q, size)),
    )
    if online is not None:
        shipping = st.number_input(
            "Versand (€)", min_value=0.0, value=None, key="shipping3" + str((q, size))
        )
        if shipping is not None:
            total = cents3(online * 100) + cents3(shipping * 100)
            st.write(
                "Online inkl. Versand · "
                + euro(total)
                + " · "
                + (
                    "Gleich teuer"
                    if total == local
                    else ("Online" if total < local else "Vor Ort")
                    + " spart "
                    + euro(abs(total - local))
                )
            )
    st.link_button(
        "Google Shopping öffnen",
        "https://www.google.de/search?"
        + urlencode({"tbm": "shop", "q": q + " " + size}),
    )


class Trip3(NamedTuple):
    order: tuple
    basket: dict
    km: float
    minutes: float
    bill: int
    travel: int
    timecost: int

    @property
    def cost(self):
        return self.bill + self.travel + self.timecost


def plan3(data, start, focus, perkm, hour, speed):
    # Pro Filiale und Suchzeile nur die günstigste passende Packung.
    shops = {}
    for q, rows in data.items():
        for p in rows:
            bucket = shops.setdefault(p.shop, {})
            if q not in bucket or p.total < bucket[q].total:
                bucket[q] = p
    if not shops:
        return None, None, False

    def dist(s):
        return haversine(start, s[2:])

    candidates = sorted(shops, key=lambda s: (-len(shops[s]), dist(s)))
    leaders = list(
        dict.fromkeys(
            min(rows, key=lambda p: (p.total, dist(p.shop))).shop
            for rows in data.values()
        )
    )
    pool = list(dict.fromkeys(candidates[:3] + leaders + candidates))[:20]

    @lru_cache(None)
    def leg(a, b):
        return haversine(a, b) * 1.3

    def trip(group):
        basket = {}
        for s in group:
            for q, p in shops[s].items():
                if q not in basket or p.total < basket[q].total:
                    basket[q] = p

        def length(path):
            points = [start] + [s[2:] for s in path] + [start]
            return sum(leg(a, b) for a, b in zip(points, points[1:]))

        km, order = min((length(path), path) for path in permutations(group))
        mins = km * 60 / speed + 6 * len(order)
        return Trip3(
            order,
            basket,
            km,
            mins,
            sum(p.total for p in basket.values()),
            cents3(km * perkm * 100),
            cents3(mins * hour * 100 / 60),
        )

    def score(t):
        measure = [t.bill + t.travel, t.cost, t.minutes][focus]
        return (-len(t.basket), measure, t.cost, t.minutes)

    limit = 2 if focus == 2 else 3
    trips = [
        trip(group) for n in range(1, limit + 1) for group in combinations(pool, n)
    ]
    best = min(trips, key=score)
    baseline = min(
        (t for t in trips if len(t.order) == 1 and set(t.basket) == set(best.basket)),
        key=lambda t: (t.cost, t.minutes),
        default=None,
    )
    return best, baseline, len(pool) < len(candidates)


def timecheck3(now, minutes):
    end = now + timedelta(minutes=minutes)
    if now.weekday() == 6 or end.weekday() == 6:
        return "Sonntag · viele Geschäfte sind geschlossen. Sonderöffnungen vor dem Losgehen prüfen."
    if now.hour < 8 or end.hour >= 20 or end.date() != now.date():
        return "Früh oder spät unterwegs · einzelne Läden könnten bei Ankunft geschlossen sein."
    return "Übliche Einkaufszeit · Öffnungszeiten und Feiertage vor dem Start prüfen."


def share3(terms, basket):
    lines = ["Preisradar · Einkaufsliste"]
    for i, title in enumerate(AISLES3):
        group = [q for q in terms if aisle3(q) == i]
        if not group:
            continue
        lines.append("\n" + title)
        for q in group:
            p = basket.get(q)
            lines.append(
                "☐ "
                + q
                + (
                    f" · {p.shop[0]} · {p.size} · {euro(p.total)} ({p.source})"
                    if p
                    else " · offen"
                )
            )
    if basket:
        lines.append(
            "\nGeplante Zwischensumme · " + euro(sum(p.total for p in basket.values()))
        )
    return "\n".join(lines)


def trip_ui3(data, terms, start):
    focus = st.radio(
        "Mein Zeit-Fokus",
        ["Maximal sparen", "Ausgewogen", "Wenig Zeit – max. 1–2 Läden"],
        index=1,
        key="focus3",
    )
    mode = st.selectbox("Unterwegs", ["Zu Fuß", "Fahrrad", "Auto"], key="transport3")
    speed, travel, cost = {
        "Zu Fuß": (4.5, "walking", 0.0),
        "Fahrrad": (15, "bicycling", 0.0),
        "Auto": (25, "driving", 0.35),
    }[mode]
    hour = st.number_input(
        "Wert meiner Zeit (€/Stunde)", 0.0, value=10.0, step=1.0, key="hour3"
    )
    perkm = st.number_input(
        "Fahrtkosten (€/km)", 0.0, value=cost, step=0.05, key="km3" + mode
    )
    st.caption(
        "Je Zeile eine Packung. Größe und Marke prüfen. Verglichen werden bis zu 3 Stopps, bei wenig Zeit 2. Schätzung für Hin- und Rückweg mit Luftlinie × 1,3, "
        + str(speed)
        + " km/h und 6 Minuten je Laden. Keine Live-Verkehrsdaten."
    )
    for q in data:
        variants = list(dict.fromkeys(p.size for p in data[q]))
        if len(variants) > 1:
            size = st.selectbox(q + " · Packung", variants, key="routepack3" + q)
            data[q] = [p for p in data[q] if same3(size) == same3(p.size)]
    trip, base, limited = plan3(
        data,
        start,
        ["Maximal sparen", "Ausgewogen", "Wenig Zeit – max. 1–2 Läden"].index(focus),
        perkm,
        hour,
        speed,
    )
    basket = {}
    if trip:
        basket = trip.basket
        if limited:
            st.caption(
                "Für die Planung wurden 20 Filialen nach Preis, Sortiment und Nähe vorausgewählt."
            )
        now = datetime.now(BERLIN)
        st.write(f"**{len(basket)} von {len(terms)} Artikeln · {euro(trip.bill)}**")
        st.caption(
            f"Rund {trip.km:.1f} km · {math.ceil(trip.minutes)} Min. · Fahrt {euro(trip.travel)} · Zeitwert {euro(trip.timecost)} · zusammen {euro(trip.cost)}"
        )
        st.info(timecheck3(now, trip.minutes))
        for i, s in enumerate(trip.order, 1):
            st.text(f"{i}. {s[0]} · {s[1]}")
            for q in sorted(basket, key=aisle3):
                p = basket[q]
                if p.shop == s:
                    st.caption(
                        f"{q} → {p.title} · {p.size} · {euro(p.total)} · {p.source}"
                    )
        if focus != "Maximal sparen" and len(trip.order) == 1 and len(basket) > 1:
            cheap, _, _ = plan3(data, start, 0, perkm, hour, speed)
            if (
                set(cheap.basket) == set(basket)
                and cheap.bill < trip.bill
                and cheap.cost > trip.cost
            ):
                st.warning(
                    f"Die günstigeren Waren sparen {euro(trip.bill - cheap.bill)}. Mit Weg und Zeit kostet die andere Route insgesamt {euro(cheap.cost - trip.cost)} mehr."
                )
        if base and base.order != trip.order:
            gain = base.bill - trip.bill
            extra = trip.cost - trip.bill - (base.cost - base.bill)
            msg = f"Gegenüber {base.order[0][0]} allein · Warenersparnis {euro(gain)}, zusätzliche Zeit- und Fahrtkosten {euro(extra)}."
            if extra > gain:
                st.warning(
                    msg
                    + " Der Umweg kostet dich rechnerisch "
                    + euro(extra - gain)
                    + " mehr."
                )
            else:
                st.success(msg + " Vorteil insgesamt " + euro(gain - extra) + ".")
        elif len(trip.order) > 1:
            st.caption(
                "Kein einzelner Laden deckt diese Auswahl ab. Ein fairer Umwegvergleich ist nicht möglich."
            )
        point = ",".join(map(str, start))
        url = "https://www.google.com/maps/dir/?" + urlencode(
            dict(
                api=1,
                origin=point,
                destination=point,
                travelmode=travel,
                waypoints="|".join(f"{s[2]},{s[3]}" for s in trip.order),
            )
        )
        st.link_button("Rundweg in Google Maps", url)
    missing = [q for q in terms if q not in basket]
    if missing:
        st.warning("Noch offen · " + ", ".join(missing))
    return basket


def dashboard3(liste, lokal, start, shops, choices, packs, fresh, gauge):
    terms = list(
        {
            q.strip().casefold(): q.strip() for q in liste.splitlines() if q.strip()
        }.values()
    )
    live = [
        (a, d)
        for a, d in lokal
        if a["art"] in (WOCHE, AKTION, "Kurzaktion", "Vor Ort") and a["preis_cent"] > 0
    ]
    data = {}
    for q in terms:
        rows = picks3(q, live, shops, choices, packs, fresh)
        if rows:
            data[q] = rows
    if gauge is None:
        gauge = st.empty()
    with st.expander("Regalpreis, Coupons & Onlinevergleich", icon=":material/sell:"):
        if not data:
            st.caption(
                "Gib zuerst einen konkreten Artikel mit lokalem Preis ein. Bei Markenwünschen bleiben reine Sortimentsrichtwerte aus der Planung heraus."
            )
        discounts = discounts3(data)
        shelf3(data, discounts, start)
    priced = {
        q: [discounted3(q, p, discounts) for p in rows] for q, rows in data.items()
    }
    with st.expander("Alles auf einer Route", icon=":material/route:"):
        if terms:
            basket = trip_ui3(priced, terms, start)
        else:
            st.caption("Füge deiner Liste Artikel hinzu, um eine Route zu planen.")
            basket = {}
    with st.expander("Laufweg & Spar-Liste teilen", icon=":material/checklist:"):
        if terms:
            text = share3(terms, basket)
            st.text_area(
                "Spar-Liste zum Teilen (WhatsApp / Notizen)",
                value=text,
                height=215,
                key="share3" + hashlib.sha256(text.encode()).hexdigest(),
            )
            st.caption(
                "Den Text kopieren und in WhatsApp oder Notizen einfügen. Es wird nichts automatisch versendet."
            )
        else:
            st.caption("Deine Liste wird hier nach Abteilungen sortiert.")
        freq = st.number_input(
            "Vergleichbare Einkäufe pro Jahr", 1, 365, 52, key="freq3"
        )
    saved = matches = 0
    for q, p in basket.items():
        others = [
            a
            for a in priced[q]
            if a.shop[0] != p.shop[0]
            and normal(a.title) == normal(p.title)
            and a.size != "k. A."
            and same3(a.size) == same3(p.size)
        ]
        if others:
            saved += min(a.price for a in others) - p.price
            matches += 1
    amount = euro(saved * freq) if matches else "–"
    note = (
        f"{euro(saved)} × {freq} Einkäufe · {matches} vergleichbare Positionen · vor Fahrt und Zeit"
        if matches
        else "Für die Hochrechnung fehlen noch vergleichbare Preise."
    )
    gauge.html(
        f'<div class="pr-save"><div class="pr-row"><b>Dein Jahres-Spar-Tacho</b><strong>{amount}</strong></div><small>{note}</small></div>'
    )
    if matches:
        st.caption(
            "Prognose gegenüber der jeweils günstigsten anderen Kette für denselben Artikel oder Richtwert in gleicher Größe. Negative Werte bedeuten Mehrkosten."
        )
    kitchen3(live, choices)
    twins3(terms, live, shops)


def einkauf(db, heute, start, liste, filterwahl, gauge=None):
    auswahl = naechste(start)
    regional = naechste(start, st.session_state.city)
    rows = db.execute(
        """SELECT * FROM angebote
        WHERE ? BETWEEN gueltig_von AND gueltig_bis
        AND (region=? OR filiale IS NOT NULL OR preisfiliale IS NOT NULL)""",
        (heute.isoformat(), city_key(st.session_state.city)),
    )
    choices = pack_options(db, auswahl)
    refs = {k: v[0] for k, v in choices.items()}
    packs = tea_packs(db, auswahl)
    fresh = fresh_local(db, auswahl)
    requested = set()
    teas = set()

    lokal = []
    for a in rows:
        if filterwahl == "Nur PDF" and (a["webid"] or a["art"] not in (WOCHE, AKTION)):
            continue
        if filterwahl == "Web und PDF" and a["art"] in ("Bestand", "Beispiel"):
            continue
        if a["preisfiliale"] and not a["filiale"]:
            a = dict(a)
            a["filiale"] = a["preisfiliale"]
        if not a["filiale"]:
            if a["markt"] not in regional:
                continue
        a, km = zuordnen(a, start, regional)

        if km <= RADIUS:
            vergleich(a, refs, packs)
            item = frisch_id(a["produkt"])
            if (
                item
                and item in fresh
                and a["grund"] is not None
                and PRODUCTS[a["gruppe"]][1] == "kg"
            ):
                a["warnung"] = ""
                best = next((r for r in fresh[item] if r[4]), None)
                if best and round(a["grund"] * 100, 6) > round(best[0], 6):
                    a["warnung"] = (
                        f"Eigenmarke laut Richtwert günstiger · {best[4]} bei {best[2]} für ca. {fresh_rate(best[6], best[5])}/kg."
                    )
            lokal.append((a, km))

    dashboard3(liste, lokal, start, auswahl, choices, packs, fresh, gauge)
    if not liste.strip() and st.session_state.get("browse") != 5:
        return
    if st.session_state.get("browse") == 5:
        today_cards(lokal, start)
        return
    card_savings = {}
    korb, fehlend, summen = [], [], {}
    gesamt = rest = sparen = vergleichbar = 0
    tipps = {}
    standard = {}
    ohne_aktion = set()
    details = []
    care = {}
    care_deals = {}
    mode_queries = set()
    mode_deals = {}
    style_searches = {}
    suggestions = {}
    search_terms = {}
    original = {}
    for line in liste.splitlines():
        if line.strip():
            original.setdefault(line.strip().casefold(), line.strip())
    for wort, typed in original.items():
        # Pro Suchzeile die Originalform inklusive Farbe und Schnitt erhalten.
        mode = mode_targets(wort)
        cosmetics = nf_targets(wort)
        if not cosmetics <= BEAUTY.keys():
            cosmetics = set()
        treffer = [
            (dict(a, mode_query=typed) if mode or cosmetics else a, km)
            for a, km in lokal
            if passt(wort, a)
        ]
        angebote = [
            (a, d) for a, d in treffer if a["art"] in (WOCHE, AKTION, "Kurzaktion")
        ]
        # Die Modeentscheidung gilt für die komplette Suchzeile, auch wenn
        # es lokal weder ein passendes Angebot noch eine bekannte Kette gibt.
        food = frozenset()
        if cosmetics:
            for item in sorted(cosmetics):
                term = typed if len(cosmetics) == 1 else item
                excluded = {
                    a["markt"]
                    for a, _ in angebote
                    if len(cosmetics) == 1 or a["gruppe"] == item
                }
                care[term, item] = excluded
            if len(cosmetics) > 1:
                care_deals.update({a["id"]: (a, d) for a, d in angebote})
                continue
            if not treffer:
                continue
        elif mode:
            mode_queries.update(mode)
            if angebote and len(mode) > 1:
                mode_deals.update({a["id"]: (a, d) for a, d in angebote})
                continue
            if not angebote:
                for item in sorted(mode):
                    entry = standard.setdefault(
                        item, {**STANDARD_PREISE[item], "cent": {}}
                    )
                    entry["cent"].update(mode_prices(item, wort))
                    style_searches.setdefault(item, []).append(typed)
                if not treffer:
                    continue
        else:
            food = pantry_targets(wort)
            if normal(wort) == "vorrat":
                food = frozenset(PANTRY)
            if not food and not treffer and (base := category(wort)) in PANTRY:
                food = frozenset({base})
            if food:
                for title in sorted(food):
                    offered = [a for a, _ in angebote if a["gruppe"] == title]
                    if not offered or (
                        title in refs
                        and all(
                            a["grund"] is not None and a["grund"] > refs[title][0]
                            for a in offered
                        )
                    ):
                        link_term = typed if len(food) == 1 else title
                        if len(food) > 1 and food_words(wort)[2]:
                            link_term = (
                                title + " " + " ".join(sorted(food_words(wort)[2]))
                            )
                        suggestions[link_term, title] = None
                if not treffer and normal(wort) != "vorrat":
                    continue
            nf = nf_targets(wort)
            if nf and not angebote:
                for product in sorted(nf):
                    if product in MODE_ITEMS:
                        standard.setdefault(
                            product,
                            {
                                **STANDARD_PREISE[product],
                                "cent": mode_prices(product, wort),
                            },
                        )
                    else:
                        standard[product] = STANDARD_PREISE[product]
                if not treffer:
                    continue
        if angebote:
            treffer = angebote
        elif (item := standard_key(wort)) and basis(wort) in (
            None,
            basis(STANDARD_PREISE[item]["menge"]),
        ):
            standard[wort] = STANDARD_PREISE[item]
            treffer = [(a, d) for a, d in treffer if a["art"] == "Vor Ort"]
            if not treffer and item != "Coca-Cola":
                continue
        wanted = fresh_targets(wort)
        requested.update(wanted)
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
                if tea_cheaper(a, a["gruppe"], packs.get(a["gruppe"]))
            }
            teas.update(tea_groups - offered)

        for k in sorted(gruppen - {None}):
            if wanted or k in tea_groups or (k == "Tee" and tea_groups):
                continue
            if k not in refs:
                continue
            if not treffer and len(gruppen - {None}) == 1:
                search_terms[k] = typed
            if k in PANTRY and food:
                # Bereits als lokale Vergleichskarte eingeplant. Ein teures
                # Angebot behält den Grundpreisvergleich auf seiner Karte.
                continue
            if not any(better_ad(a, k, refs[k][0]) for a, _ in treffer):
                tipps[k] = choices[k]
                if not any(a["gruppe"] == k for a, _ in angebote):
                    ohne_aktion.add(k)
        if not treffer:
            if wanted or tea_groups & packs.keys():
                continue
            if wort in standard or food:
                continue
            fehlend.append(wort)
            continue
        # Bei unterschiedlicher Packungsgröße entscheidet der vergleichbare Grundpreis.
        cheaper = [
            pair
            for pair in treffer
            if pair[0]["gruppe"] in refs
            and better_ad(pair[0], pair[0]["gruppe"], refs[pair[0]["gruppe"]][0])
        ]
        if len(gruppen) != 1 or wanted or tea_groups:
            cheaper = []
        a, km = min(
            cheaper or treffer,
            key=lambda x: (
                bool(tea_groups) and x[0]["art"] not in (WOCHE, AKTION, "Kurzaktion"),
                x[0]["grund"] if cheaper else 0,
                x[0]["preis_cent"],
                bool(x[0]["hinweis"]),
                x[1],
                x[0]["art"] != AKTION,
            ),
        )
        if len(treffer) > 1:
            details.append((wort, treffer, a))
        key = f"korb_{a['id']}_{wort}"
        card_savings[key] = comparison(a, treffer)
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
    for a, d, key in korb:
        if a["gruppe"] in BEAUTY:
            care_deals.pop(a["id"], None)
            karte(a, d, start, key, card_savings[key])
    for a, d in sorted(care_deals.values(), key=lambda x: (x[0]["preis_cent"], x[1])):
        karte(a, d, start, None, scope="care")
    show_beauty(start, care)
    if mode_queries:
        show_sales(db, heute, regional, original)
        for a, km, key in korb:
            if a["gruppe"] in MODE_ITEMS:
                mode_deals.pop(a["id"], None)
                karte(a, km, start, key, card_savings[key])
    if "saved_list" in st.session_state:
        st.button(
            "Zurück zu meiner Liste",
            key="result_return",
            on_click=chip_action,
            args=("back",),
            icon=":material/undo:",
        )
    if mode_deals:
        order = sorted(
            mode_deals.values(),
            key=lambda pair: (
                not seasonal(pair[0]["gruppe"], heute),
                pair[0]["preis_cent"],
                pair[1],
            ),
        )
        st.subheader("Modeangebote in deiner Nähe")
        for a, d in order[:6]:
            karte(a, d, start, None)
        if len(order) > 6:
            with st.expander(
                f"Weitere {len(order) - 6} Modeangebote",
                key="mode_more",
                on_change="rerun",
            ) as more:
                if more.open:
                    for a, d in order[6:]:
                        karte(a, d, start, None)
    if mode_queries:
        mode_flyers(db, heute, start, filterwahl, original)
    terms = list(
        dict.fromkeys(
            q
            for queries in style_searches.values()
            for q in queries
            if style_parts(q)[1]
        )
    )
    if terms:
        st.html('<div class="pr-type">Mode · ' + escape(" · ".join(terms)) + "</div>")
        st.caption(
            "Kein konkreter Aktionspreis mit allen gewünschten Merkmalen gefunden. Die Richtpreise gelten für die Artikelgruppe. Farbe, Material, Schnitt und Verfügbarkeit bitte beim Händler prüfen."
        )
    if standard.keys() & MODE_ITEMS:
        chains = set(naechste(start))
        missing = [
            k
            for k in standard
            if k in MODE_ITEMS and not chains.intersection(standard[k]["cent"])
        ]
        if missing:
            st.caption(
                "Für diese Artikel fehlt ein Richtpreis mit Filialbezug. Die folgenden Spannen gelten überregional für die Artikelgruppe."
            )
            for item in missing:
                cents = standard.pop(item)["cent"].values()
                st.caption(f"{item} · {euro(min(cents))} – {euro(max(cents))}")
    if len(standard) > 3:
        if standard.keys() & MODE_ITEMS:
            st.caption(
                "Standardmarke / Richtpreis – kein bestätigter Aktionspreis für den Artikel"
            )
        if standard.keys() - MODE_ITEMS:
            st.caption("Eigenmarke / Standardpreis – aktuell kein Sonderangebot")
        st.caption(
            "Modellwerte für vergleichbare Produkte. Markenbeispiele und Verfügbarkeit sind nicht vor Ort bestätigt."
        )
    for query, entry in sorted(
        standard.items(), key=lambda row: not seasonal(row[0], heute)
    ):
        if query in NF_TERMS:
            if not standard_cards(
                start,
                query,
                entry["menge"],
                entry["cent"],
                direct=len(standard) <= 3
                or (query == "Sneaker" and set(standard) == STREETWEAR)
                or (query == "Schuhe" and set(standard) == FOOTWEAR),
                nonfood=True,
                search_term=style_searches.get(query),
            ):
                st.info(f"{query} · Keine passende Filiale mit Richtwert im Umkreis.")
            continue
        title = (
            "Coca-Cola"
            if standard_key(query) == "Coca-Cola"
            else normal(MENGE.sub(" ", query)).title()
        )
        if not standard_cards(
            start,
            title,
            entry["menge"],
            entry["cent"],
            direct=True,
            search_term=original.get(query, title),
        ):
            st.info(
                f"{title} · Keine Filiale mit hinterlegtem Standardpreis innerhalb von 5 km."
            )
    if tipps:
        st.subheader("Eigenmarken und Richtwerte im Umkreis")
        st.caption(
            "Typische Packungen ohne Pfand. Modellpreise sind keine bestätigten Filialpreise und zählen nicht zur Summe. Kategorievergleiche zeigen nur das Preisniveau, keine bestätigte Eigenmarke."
        )
        for k, options in tipps.items():
            tipp(k, options, start)
            if k in ohne_aktion:
                standard_cards(
                    start,
                    k,
                    pack_title(k),
                    {
                        chain: pack_cents(k, rate)
                        for rate, chain, *_ in reversed(options)
                    },
                    search_term=search_terms.get(k),
                )
    if len(requested) > 1:
        fresh_cards(requested, fresh, lokal, start)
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
            elif targets(query) & tipps.keys():
                fehlend.remove(query.casefold())
    show_fallbacks(hints)
    drink_info(
        records,
        [q for q in liste.splitlines() if not drink_targets(q) <= TEA_RANGE | {"Tee"}],
    )
    if korb:
        with st.container(key="panel_summary"):
            st.html(
                f'<div class="summe">Gesamt {euro(gesamt)} · Offen {euro(rest)}</div>'
            )
            if vergleichbar:
                st.html(
                    f'<div class="pr-save">Ersparnis für {vergleichbar} Artikel · <em>{euro(sparen)}</em></div>'
                )
                st.caption(
                    "Gegenüber dem günstigsten anderen Markt bei gleichem Namen und gleicher Menge."
                )
            else:
                st.caption("Keine passenden Vergleichspreise für die Ersparnis.")
            for markt, werte in sorted(summen.items()):
                st.write(f"**{markt}** · {len(werte)} Artikel – {euro(sum(werte))}")
            st.button("Alle Häkchen zurücksetzen", on_click=reset, width="stretch")
        for a, km, key in korb:
            if a["gruppe"] not in BEAUTY and (
                not mode_queries or a["gruppe"] not in MODE_ITEMS
            ):
                karte(a, km, start, key, card_savings[key])
        with st.expander(
            "Einkaufszettel kopieren oder teilen", icon=":material/share:"
        ):
            export(korb, fehlend, gesamt, rest, hints)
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
                        f" · {rate_label(item)}/{PRODUCTS[item['gruppe']][1]}"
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
                            f"{shop_street(item['markt'], item['strasse'], item['lat'], item['lon'])}, {item['plz']} · {dist:.1f} km Luftlinie"
                        )
                    if item["gruppe"] in MODE_ITEMS and item["markt"] in FASHION_RULES:
                        st.html(
                            fashion_links(
                                item["markt"],
                                search_anchor(
                                    item["markt"],
                                    item.get("mode_query", item["produkt"]),
                                ),
                            )
                        )
                    if item["gruppe"] in BEAUTY:
                        st.html(
                            beauty_links(
                                item.get("mode_query", item["produkt"]), item["markt"]
                            )
                        )
                        st.html(
                            f'<a href="{route(start, item, "walking")}" target="_blank" rel="noopener noreferrer">Fußweg</a>'
                        )
                    st.html(uber_offer(item))
                    if item["warnung"]:
                        st.warning(item["warnung"])
    if len(requested) == 1:
        fresh_cards(requested, fresh, lokal, start)
    tea_prices(
        db,
        teas,
        packs,
        start,
        heute,
        {a["gruppe"] for a, _ in lokal if a["art"] in (WOCHE, AKTION, "Kurzaktion")},
    )
    if mode_queries:
        local_fashion(start, original)
    for wort in fehlend:
        query = original[wort]
        if normal(query) and not mode_targets(query):
            suggestions[query, None] = None
    estimated_products(start, suggestions, choices)


STANDARD = START
PUNKT = CENTER


def meta(db, key, default=None):
    row = db.execute("SELECT wert FROM radar_meta WHERE name=?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def setze(db, key, wert):
    db.execute(
        "INSERT OR REPLACE INTO radar_meta(name,wert) VALUES (?,?)",
        (key, json.dumps(wert)),
    )


def reservieren(db, manuell=False, jetzt=None, region="koeln"):
    jetzt = jetzt or datetime.now(BERLIN)
    ts = jetzt.timestamp()
    with db:
        db.execute("BEGIN IMMEDIATE")
        lauf = meta(db, region + ":lauf", 0)
        if 0 < lauf + 300 - ts <= 300:
            return None
        zuletzt = meta(db, region + ":erfolg", 0)
        versuch = meta(db, region + ":versuch", 0)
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
        setze(db, region + ":lauf", ts)
        setze(db, region + ":versuch", ts)
        return ts


def abruf_starten(datei, token, manuell, city):
    region = city_key(city)
    # Der Hintergrundthread verwendet eine eigene SQLite-Verbindung.
    with closing(sqlite3.connect(datei, timeout=20)) as db:
        try:
            status = aktualisieren(
                db, datetime.fromtimestamp(token, BERLIN).date(), city
            )
        except Exception:
            status = ["Abruf fehlgeschlagen. Gespeicherte Preise bleiben verfügbar."]
        ok = any("Angebote geprüft" in zeile for zeile in status)
        with db:
            db.execute("BEGIN IMMEDIATE")
            if meta(db, region + ":lauf") == token:
                if ok:
                    setze(db, region + ":erfolg", token)
                setze(db, region + ":bericht", [token, ok, manuell, status])
                setze(db, region + ":lauf", 0)


@st.fragment(run_every=2)
def fortschritt(region):
    with closing(sqlite3.connect(DB, timeout=15)) as db:
        token = meta(db, region + ":lauf", 0)
    if not 0 <= datetime.now(BERLIN).timestamp() - token < 300:
        st.rerun()
    st.caption("Wochenprospekte werden aktualisiert …")


def autostart(db, city):
    region = city_key(city)
    manuell = st.session_state.pop("abruf_jetzt", False)
    token = reservieren(db, manuell, region=region)
    if token is not None:
        Thread(
            target=abruf_starten, args=(DB, token, manuell, city), daemon=True
        ).start()
    lauf = meta(db, region + ":lauf", 0)
    if 0 <= datetime.now(BERLIN).timestamp() - lauf < 300:
        st.session_state.wartet = lauf
        fortschritt(region)
        return
    bericht = meta(db, region + ":bericht")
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


def adresse_speichern():
    s = st.session_state
    text = s.wohnort.strip()
    try:
        if not text:
            raise ValueError("Bitte Adresse, PLZ oder Stadt eingeben.")
        if s.exakt:
            try:
                punkt, city = locate(text)
            except (
                requests.RequestException,
                ValueError,
                TypeError,
                KeyError,
                AttributeError,
            ):
                # Lokale Ortsdaten und Kölner Straßenverzeichnis bleiben verfügbar.
                punkt, city = resolve(text, True, online_tried=True)
        else:
            punkt, city = resolve(text, False)
        s.manual_city = city
        s.standort_aktiv = (text, punkt, s.exakt)
        gps_reset()
        s.wohnort = text
        s.has_manual = True
        remember_location()
    except (ValueError, sqlite3.Error) as e:
        s.ortfehler = str(e) + " Der bisherige Standort bleibt aktiv."


GPS_LIMIT = 1000
STORAGE_KEY = "preisradar.location.v1"


def remember_location(clear=False):
    s = st.session_state
    manual = None
    if s.get("has_manual"):
        address, point, exact = s.standort_aktiv
        manual = dict(
            address=address, point=list(point), city=s.manual_city, exact=exact
        )
    gps = None
    if "gps_punkt" in s:
        gps = dict(
            address=s.get("gps_adresse", ""),
            point=list(s.gps_punkt),
            city=s.get("gps_city", ""),
            accuracy=s.gps_accuracy,
        )
    value = None if clear else dict(radius_km=RADIUS, manual=manual, gps=gps)
    s.location_write = dict(id=uuid4().hex, key=STORAGE_KEY, value=value)


def write_location():
    s = st.session_state
    if "location_write" not in s:
        return
    writer = st.components.v2.component(
        "preisradar_store_location",
        html="<span hidden></span>",
        js="""
        export default function({data,setTriggerValue}) {
            if (window.__preisradarWrite === data.id) return;
            window.__preisradarWrite = data.id;
            try {
                if (data.value === null) localStorage.removeItem(data.key);
                else localStorage.setItem(data.key, JSON.stringify(data.value));
            } catch (_) {
                setTriggerValue("blocked",data.id);
            }
        }""",
    )
    if writer(
        key="save_location", data=s.location_write, on_blocked_change=lambda: None
    ).blocked:
        st.caption("Browserspeicher gesperrt. Änderungen gelten nur für diese Sitzung.")


def valid_point(point):
    return (
        isinstance(point, list)
        and len(point) == 2
        and all(type(v) in (float, int) and -180 <= v <= 180 for v in point)
        and inside(*point)
    )


def precise(value):
    return type(value) in (float, int) and 0 <= value <= GPS_LIMIT


def restore_location(value):
    if not isinstance(value, dict) or value.get("radius_km") != RADIUS:
        return False

    def valid(item):
        return (
            isinstance(item, dict)
            and valid_point(item.get("point"))
            and all(
                isinstance(item.get(k), str) and len(item[k]) <= 512
                for k in ("address", "city")
            )
        )

    s = st.session_state
    manual, gps = value.get("manual"), value.get("gps")
    use_manual = (
        valid(manual)
        and manual["address"].strip()
        and type(manual.get("exact")) is bool
    )
    use_gps = valid(gps) and precise(gps.get("accuracy"))
    if not (use_manual or use_gps):
        return False
    gps_reset()
    if use_manual:
        s.has_manual = True
        s.manual_city = manual["city"]
        s.standort_aktiv = (manual["address"], tuple(manual["point"]), manual["exact"])
        s.wohnort, _, s.exakt = s.standort_aktiv
    if use_gps:
        s.gps_punkt = tuple(gps["point"])
        s.gps_accuracy = gps["accuracy"]
        s.gps_city = gps["city"]
        s.gps_adresse = gps["address"]
        s.gps_feld_aktualisieren = True
        if not s.gps_adresse:
            start_reverse()
    return True


def start_reverse():
    s = st.session_state
    _, _, _, last, lock = resources()
    s.gps_job = reverse_pool().submit(gps_address, s.gps_punkt, last, lock)


def forget_location():
    s = st.session_state
    gps_reset()
    s.has_manual = False
    s.manual_city = "Köln"
    s.standort_aktiv = (START, CENTER, True)
    s.wohnort, s.exakt = START, True
    remember_location(clear=True)


GPS_JS = """
export default function({parentElement, data, setTriggerValue, setStateValue}) {
    const button = parentElement.querySelector("button");
    const auto = data.auto;
    const token = data.token;
    // Keep only request identifiers. A Streamlit rerender can remount the component.
    const state = window.__preisradarGPS ??= {started:null, active:null};
    const request = () => {
        if (auto && state.started === token) return;
        if (auto) state.started = token;
        if (auto && !data.skipStored) {
            try {
                const saved = JSON.parse(localStorage.getItem(data.key));
                if (saved) {
                    setStateValue("ort", {token, saved});
                    return;
                }
            } catch (_) { /* Privater Modus oder ungültiger Eintrag */ }
        }
        const id = Symbol();
        state.active = id;
        if (button) {
            button.disabled = true;
            button.textContent = "Standort wird ermittelt …";
        }
        const finish = (point, accuracy=null) => {
            if (state.active !== id) return;
            state.active = null;
            if (button) {
                button.disabled = false;
                button.textContent = "Oder GPS-Standort verwenden";
            }
            (auto ? setStateValue : setTriggerValue)("ort", {token, point, accuracy});
        };
        try {
            if (!window.isSecureContext || !navigator.geolocation ||
                (auto && window.location.protocol !== "https:")) {
                finish(null);
                return;
            }
            navigator.geolocation.getCurrentPosition(
                pos => {
                    const {latitude,longitude,accuracy} = pos.coords;
                    const ok = Number.isFinite(accuracy) && accuracy >= 0 && accuracy <= data.limit;
                    finish(ok ? [latitude, longitude] : null, ok ? accuracy : -1);
                },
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
    s.pop("gps_accuracy", None)
    s.pop("gps_city", None)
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
    if auto and "saved" in event:
        if restore_location(event["saved"]):
            return True
        # Unbrauchbare Browserdaten einmal überspringen, dann regulärer GPS-Start.
        s.gps_auto = True
        s.skip_stored = True
        s.gps_token = uuid4().hex
        st.rerun()
    point = event.get("point")
    accuracy = event.get("accuracy")
    if point is None and accuracy is None:
        return False
    if not precise(accuracy):
        s.ortfehler = "Hinweis: Dein Gerät liefert nur eine ungefähre Netz-Ortung – für exakte Ergebnisse bitte Straße & PLZ eingeben"
        return False
    if not valid_point(point):
        return False
    gps_reset()
    s.gps_punkt = tuple(point)
    s.gps_accuracy = accuracy
    s.gps_feld_aktualisieren = True
    remember_location()
    start_reverse()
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
            ", ".join(filter(None, [house, town])) or payload.get("display_name") or "",
            city_of(a),
        )
    except (requests.RequestException, ValueError, TypeError, AttributeError):
        return "", ""


@st.fragment(run_every=1)
def gps_progress():
    s = st.session_state
    job = s.get("gps_job")
    if job is not None and job.done():
        s.pop("gps_job")
        s.gps_adresse, s.gps_city = job.result()
        remember_location()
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
            data={
                "auto": True,
                "token": s.gps_token,
                "key": STORAGE_KEY,
                "skipStored": s.get("skip_stored", False),
                "limit": GPS_LIMIT,
            },
            on_ort_change=lambda: None,
        ).ort
        if event is not None:
            s.exakt = s.standort_aktiv[2]
            gps_result(event, True)


def gespeicherten_ort_aktivieren():
    s = st.session_state
    gps_reset()
    s.wohnort, _, s.exakt = s.standort_aktiv
    remember_location(clear=not s.get("has_manual"))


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
    with st.container(key="location_sync", gap=None):
        write_location()
    with st.expander(
        label + f" · {RADIUS} km", key="location_panel", icon=":material/location_on:"
    ):
        with st.form("adresse_form", enter_to_submit=True, border=False):
            st.text_input(
                "Adresse, PLZ oder Stadt",
                key="wohnort",
                placeholder="z. B. Marienplatz, München",
                max_chars=512,
            )
            st.form_submit_button(
                "Adresse übernehmen",
                type="primary",
                width="stretch",
                on_click=adresse_speichern,
            )
            st.checkbox("Deutschlandweit online suchen (Nominatim)", key="exakt")
        st.caption(
            "Letzter Standort und eigene Adresse bleiben in diesem Browser gespeichert. Bei GPS-Freigabe erhält Nominatim die Koordinaten zur Adresssuche, Overpass (overpass-api.de, bei Ausfall overpass.private.coffee) den gerundeten Suchpunkt. Für Prospekte wird der Ortsname übermittelt. Ausgewählte Städte und PLZ funktionieren offline."
        )
        gps = st.components.v2.component(
            "preisradar_gps",
            js=GPS_JS,
            html='<button type="button">Oder GPS-Standort verwenden</button>',
            css="""button {background:#004535;color:#fff;font:800 16px sans-serif;
                border:0;border-radius:12px;width:100%;min-height:46px;padding:10px;cursor:pointer}""",
        )
        event = gps(
            key="gps",
            data={"auto": False, "token": s.gps_token, "limit": GPS_LIMIT},
            on_ort_change=lambda: None,
        ).ort
        if gps_result(event, False):
            st.rerun()
        if "gps_punkt" in s or s.wohnort != adresse_text:
            st.button(
                "Adresse verwenden · " + adresse_text,
                on_click=gespeicherten_ort_aktivieren,
            )
        if s.get("has_manual") or "gps_punkt" in s:
            st.button("Gespeicherte Standorte löschen", on_click=forget_location)
    if s.get("ortfehler"):
        st.caption(s.ortfehler)
    return s.get("gps_punkt", punkt)


def amazon_search(parts):
    return parts.hostname in (
        "amazon.de",
        "www.amazon.de",
        "amazon.com",
        "www.amazon.com",
    ) and parts.path.rstrip("/") in ("", "/s")


def partner_link(raw, term=""):
    """Nur HTTPS. Kurz-, Produkt- und Trackinglinks unverändert lassen."""
    url = raw.strip()
    if not url or re.search(r"[\s\\\x00-\x1f]", url):
        return ""
    try:
        parts = urlsplit(url)
        if parts.scheme != "https" or not parts.hostname or parts.username is not None:
            return ""
        if parts.port == 0:
            return ""
    except ValueError:
        return ""
    if term and amazon_search(parts):
        params = [
            (k, v)
            for k, v in parse_qsl(parts.query, keep_blank_values=True)
            if k != "k"
        ]
        params.append(("k", term))
        return parts._replace(path="/s", query=urlencode(params)).geturl()
    return url


def partner_cards(liste, top):
    term = "" if top else next((s.strip() for s in liste.splitlines() if s.strip()), "")
    amazon = partner_link(AMAZON_PARTNER_URL, term)
    awin = partner_link(AWIN_PARTNER_URL)
    if not (amazon or awin):
        return
    st.html("""<style>
    .pr-partner .pr-ad{font-size:.83rem;font-weight:650;color:#5a6250}
    .pr-partner a,.pr-partner a:visited{display:block;text-align:center;padding:12px;
      border-radius:14px;background:#edf6ed;color:#0f5132;font-weight:700;
      font-size:.96rem;line-height:1.45;text-decoration:none}
    .pr-partner.amz a{background:#fff1cf;color:#774000}
    .pr-partner a:hover{filter:brightness(.96);text-decoration:underline}
    </style>""")

    def card(code, url, title, button):
        with st.container(key="panel_partner_" + code):
            st.html(f"""<section class="pr-card pr-partner {code}">
            <span class="pr-ad">Anzeige • Partner-Tipp</span>
            <b>{escape(title)}</b>
            <a href="{escape(url, quote=True)}" target="_blank"
               rel="sponsored nofollow noopener noreferrer">{escape(button)}</a>
            </section>""")

    if amazon:
        dynamic = bool(term and amazon_search(urlsplit(amazon)))
        card(
            "amz",
            amazon,
            f"Amazon · {term}" if dynamic else "Amazon PartnerNet",
            "🛒 Aktuellen Suchbegriff auf Amazon prüfen & Vorrat sparen"
            if dynamic
            else "🛒 Partnerangebot auf Amazon prüfen",
        )
    if awin:
        card(
            "awin",
            awin,
            "🎁 Einkauf liefern lassen oder Cashback sichern",
            "Jetzt Partner-Vorteil prüfen",
        )


def legal_footer():
    with st.expander("⚖️ Impressum & Datenschutz"):
        st.markdown("**Anbieter und Verantwortlicher für den Datenschutz**")
        st.text(
            "[Vor- und Nachname / Firma]\n[Straße und Hausnummer]\n[PLZ und Ort, Land]\n[E-Mail-Adresse]"
        )
        st.markdown("**Werbung und Partnerlinks**")
        st.write(
            "Als Amazon-Partner verdiene ich an qualifizierten Verkäufen. "
            "Auch über AWIN kann ich bei einem Einkauf oder einer anderen vergüteten Aktion eine Provision erhalten. "
            "Die Anzeigen beeinflussen die Reihenfolge der Preisvergleiche nicht."
        )
        st.write(
            "Beim Öffnen eines Partnerlinks erhält der Anbieter unter anderem deine IP-Adresse und die Partnerkennung. "
            "Bei der Amazon-Suche wird der angezeigte Suchbegriff übermittelt. Bei mehreren Artikeln ist das die erste ausgefüllte Zeile. "
            "Die Anbieter können Cookies oder ähnliche Verfahren zur Zuordnung einsetzen."
        )
        if partner_link(UBER_PARTNER_URL):
            st.write(
                "Anzeige / Affiliate-Link · Bei einer qualifizierten Fahrt über den Uber-Link kann ich eine Provision erhalten."
            )
        st.markdown("**Produktsuche bei Händlern**")
        st.write(
            "Wenn du einen Suchlink anklickst, erhält die jeweilige Seite den Suchbegriff und deine IP-Adresse. Bei „Websuche“ und „Google Shopping“ erhält Google zusätzlich den Händlernamen. Die Suchlinks enthalten keine Standortkoordinaten. Onlinepreise und das Sortiment der Filiale können voneinander abweichen."
        )
        st.markdown("**Fahrten mit Uber**")
        st.write(
            "Wenn du auf „🚕 Mit Uber hinfahren“ klickst, öffnest du eine externe Seite oder die App von Uber (Uber Technologies Inc. / Uber B.V.). "
            "Der direkte Link übermittelt den Namen und die Zielkoordinaten des gewählten Marktes. Deinen genauen Abholort gibt Preisradar dabei nicht weiter. "
            "Uber kann abhängig von deinen Geräteeinstellungen deinen Standort selbst ermitteln."
        )
        st.write(
            "Links mit „Anzeige / Affiliate-Link“ können über einen Werbepartner führen. "
            "Dieser kann deine IP-Adresse, die Partnerkennung und bei einem Link mit Fahrtziel auch die Zieldaten erhalten. "
            "Bei einer qualifizierten Fahrt kann ich eine Provision erhalten. Bei Partnerlinks ohne Zielangabe wählst du den Markt in Uber selbst aus."
        )
        st.markdown(
            "[Datenschutz bei Uber](https://www.uber.com/legal/de/document/?name=privacy-notice&country=germany&lang=de)"
        )
        st.markdown("**Standort und Karten**")
        st.write(
            "Preisradar merkt sich die letzte manuelle Adresse und gegebenenfalls den letzten GPS-Standort mit Koordinaten und Suchradius im lokalen Browserspeicher (LocalStorage). "
            "Beim Öffnen werden die Angaben an diese App übertragen. Wer dasselbe Browserprofil nutzt, kann sie sehen. Du kannst sie im Standortbereich löschen. "
            "Nach deiner Browserfreigabe verwendet Preisradar den Gerätestandort für die Filialsuche im Umkreis von 5 km. "
            "Du kannst die Freigabe im Browser widerrufen oder eine Adresse eingeben. "
            "Nominatim von OpenStreetMap erhält für die Adresssuche den eingegebenen Ort oder die auf fünf Nachkommastellen gerundeten Koordinaten. "
            "Für Kölner Adressen kann zusätzlich das Geoportal der Stadt Köln abgefragt werden."
        )
        st.write(
            "Overpass erhält den auf zwei Nachkommastellen gerundeten Suchpunkt. Die App speichert die Filialdaten mit diesem Punkt in SQLite zwischen. "
            "Für regionale Prospekte wird der Ortsname verwendet. Beim Öffnen einer Route erhält Google Maps Start und Ziel."
        )
        st.markdown(
            "[Datenschutz bei OpenStreetMap](https://osmfoundation.org/wiki/Privacy_Policy) · [Amazon](https://www.amazon.de/gp/help/customer/display.html?nodeId=GX7NJQ4ZB8MHFRNJ) · [AWIN](https://www.awin.com/de/datenschutzerklarung)"
        )
        st.markdown("**Gemeinsame Daten**")
        st.write(
            "Deine Einkaufsliste bleibt nur in deiner aktuellen Sitzung. Eingetragene Marktpreise und übernommene Prospektangebote liegen in der gemeinsamen Datenbank. "
            "Andere Nutzer dieser App können diese Einträge sehen. Bitte dort keine privaten Angaben eintragen."
        )
        st.caption(
            "Für Fragen, Auskunft, Berichtigung oder Löschung nutze die oben angegebene E-Mail-Adresse."
        )


def main(db):
    heute = datetime.now(BERLIN).date()
    setup(db, heute)
    st.html("""<style>
#MainMenu,footer,header,[data-testid="stToolbar"]{visibility:hidden;height:0}
.stApp{--pine:#0f5132;--ink:#19392e;--line:#e4e9e1;--shadow:0 6px 20px #3b4c3610,0 1px 3px #3b4c3608;background:linear-gradient(150deg,#faf8f5,#f1f5f2) fixed;color:var(--ink);color-scheme:light}
.stMain .block-container{max-width:680px;padding:1.35rem 1rem 5rem}
.stMain [data-testid="stVerticalBlock"]{gap:.8rem}
.stMain :is(h1,h2,h3,label,[data-testid="stWidgetLabel"] p){color:var(--ink)}
.stMain h3{font-size:1.28rem;letter-spacing:-.03em;padding:.35rem 0}
.stMain [data-testid="stCaptionContainer"] p,.stMain small{color:#586c61;line-height:1.45}
.stMain :is(.stForm,[data-testid="stExpander"] details,[data-testid="stVerticalBlockBorderWrapper"],[data-testid="stVerticalBlock"][class*="st-key-panel"],.st-key-searchbox,.st-key-mast,.stAlert){background:white;border:1px solid var(--line);border-radius:16px;box-shadow:var(--shadow)}
.stMain :is(.st-key-searchbox,[class*="st-key-panel"]){padding:1.15rem}
.stMain details summary{color:var(--pine);font-weight:650;border-radius:16px;padding:.65rem .85rem}
.stMain details summary:hover{background:#f0f8ef;color:var(--pine)}
.stMain :is([data-baseweb="input"],[data-baseweb="base-input"],[data-baseweb="textarea"],[data-baseweb="select"]>div,textarea,input,[data-testid="stFileUploaderDropzone"]){background:#fff;color:var(--ink);-webkit-text-fill-color:var(--ink)}
.stMain :is([data-baseweb="input"],[data-baseweb="textarea"],[data-baseweb="select"]>div,[data-testid="stFileUploaderDropzone"]){border-radius:16px;border:1px solid #d6e1d7;box-shadow:0 2px 6px #32492209;min-height:44px}
.stMain :is([data-baseweb="input"],[data-baseweb="textarea"],[data-baseweb="select"]>div):focus-within{border-color:#16a34a;box-shadow:0 0 0 3px #16a34a22}
.stMain .st-key-zettel textarea::placeholder{color:#757b79!important;-webkit-text-fill-color:#757b79!important;opacity:1}
.stMain textarea{font-size:1rem;line-height:1.45;padding:.7rem 1rem}
.stMain button[kind],.wege a{background:#edf6ed;color:var(--pine);border:1px solid #daeadb;font-weight:650;border-radius:14px;min-height:44px;transition:transform .18s,box-shadow .18s,background .18s}
.stMain button[kind] p{font-weight:650;color:inherit}
.stMain button[kind]:hover,.wege a:hover{color:#134e35;background:#dcf4e3;transform:translateY(-1px)}
.stMain button[kind*="primary" i],.stMain .st-key-discover button{background:linear-gradient(112deg,#0f5132,#0e8146);border:0;color:white;box-shadow:0 5px 13px #0f513228;min-height:50px}
.stMain .st-key-discover button:hover{background:linear-gradient(112deg,#0f603c,#10894d);box-shadow:0 6px 16px #0f51323a;transform:translateY(-2px)}
.stMain :is(button,a,summary):focus-visible{outline:3px solid #df9010;outline-offset:3px}
.stMain .st-key-mast.st-key-mast{background:linear-gradient(112deg,#eff6e7 1%,#e0f1df 67%,#f9efcc);padding:1.4rem;position:relative;overflow:hidden;border:1px solid #dce9d6;border-radius:24px;gap:.65rem}
.pr-hero{position:relative;isolation:isolate}
.pr-hero h1{font-size:clamp(1.7rem,6.6vw,2.4rem);line-height:1.06;font-weight:820;letter-spacing:-.05em;color:#103f30;padding:0;display:flex;align-items:center;gap:.48rem}
.pr-hero h1 span{display:block;color:#187844;font-weight:720}
.pr-hero h1 .pr-icon{width:1.16em;height:1.16em;align-self:flex-start;margin-top:.02em}
.pr-hero p{margin:.75rem 0 0;max-width:60%;font-size:1rem;line-height:1.42;color:#355844;text-wrap:pretty}
.pr-art{position:absolute;width:40%;height:auto;max-height:210px;right:-2%;top:60%;transform:translateY(-50%);z-index:0;pointer-events:none}
.stMain .st-key-mast details:not([open]){background:#ffffffde;box-shadow:0 2px 6px #1843240c;border-radius:28px;width:fit-content;max-width:100%}
.stMain .st-key-mast details:not([open]) summary{padding:.52rem .8rem;min-height:42px}
.stMain .st-key-mast summary p{font-size:.87rem;font-weight:650}
.stMain .st-key-schnell{gap:.42rem}
.stMain .st-key-schnell button{min-height:39px;border-radius:24px;padding:.3rem .72rem;background:#f3f8f2;border:1px solid #dfeadd;color:#245a3d;white-space:nowrap}
.stMain .st-key-schnell button p{font-size:.86rem}
.stMain .st-key-schnell button:hover{background:#dff3df;border-color:#84bf92}
.stMain .st-key-schnell .st-key-top button,.pr-best{background:#fff1cf;color:#804201;border-color:#f8d57e}
.stMain .st-key-schnell .st-key-active button{background:#0f5132;color:white}
.stMain .st-key-searchbox{gap:.68rem}
.pr-title{font-size:1.26rem;font-weight:760;letter-spacing:-.03em;color:#133f2e}
.pr-tag,.pr-best,.pr-shop,.pr-type{display:inline-flex;align-items:center;padding:5px 10px;font-size:.81rem;font-weight:740;line-height:1.35;border-radius:10px}
.pr-best{border:1px solid #f6d990;border-radius:30px}
.pr-tag{background:#f3f4ed;color:#516251}
.sale-season,.sale-actions{display:flex;align-items:center;gap:5px 12px;flex-wrap:wrap;margin:4px 0}
.sale-season span{background:#982d23;color:white;font-size:.81rem;font-weight:750;border-radius:20px;padding:5px 10px}
.sale-actions>div{flex:1 1 155px;min-width:0}
.stMain a.sale-link,.stMain a.sale-link:visited{color:#873617;background:#fff0d6;padding:8px 10px;border-radius:12px;font-weight:650;font-size:.9rem;overflow-wrap:anywhere}
.stMain a.sale-link:hover{background:#ffe0a6}
.sale-note{background:#fff8e9;border:1px solid #efcc86;border-left:5px solid #c25324;padding:15px;border-radius:16px;margin-bottom:8px}
.pr-type{background:#e8f7ed;color:var(--pine)}
.pr-row{display:flex;align-items:center;flex-wrap:wrap;gap:8px;justify-content:space-between}
.pr-card{display:grid;gap:10px;overflow-wrap:anywhere;line-height:1.5}
.pr-card b{font-size:1.2rem;line-height:1.23;letter-spacing:-.02em}
.pr-product{flex:1 1 50%;min-width:0}
.pr-product small{display:block;margin-top:3px}
.pr-card strong{font-size:1.85rem;line-height:1.2;letter-spacing:-.045em;color:#0f5132;white-space:nowrap}
.fertig b,.fertig strong{text-decoration:line-through;opacity:.6}
.pr-save{background:#edf9ef;color:#116633;border-left:4px solid #16a34a;padding:.7rem .8rem;border-radius:10px;font-size:.93rem}
.pr-save em{font-weight:800;font-style:normal}
.pr-card a{color:#0f6945}
.pr-card mark{background:#fff1cf;color:#804201;padding:3px 6px;border-radius:6px}
.summe{background:#e7f7e9;color:#0f5132;font-size:1.1rem;font-weight:750;text-align:center;border-radius:12px;padding:14px}
.pr-uber{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:4px 10px;margin-top:6px}
.stMain .pr-uber small{font-size:.77rem;color:#59665f}
.stMain .pr-uber a,.stMain .pr-uber a:visited{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:7px 12px;border:1px solid #e7dfcf;border-radius:14px;background:#faf7ef;color:#304638;font-size:.9rem;font-weight:650;text-decoration:none}
.stMain .pr-uber a:hover,.stMain .pr-uber a:focus-visible{background:#f4ead5;border-color:#c69b50}
@media(max-width:480px){.pr-uber a{width:100%}}
.stMain .pr-standard{gap:4px;padding:12px 0;border-bottom:1px solid var(--line)}
.stMain .pr-standard b{font-size:1rem}
.stMain .pr-standard strong{font-size:1.35rem}
.pr-travel{display:grid;grid-template-columns:minmax(65px,1fr) minmax(0,2fr);gap:8px;align-items:end}
.pr-travel .pr-uber{display:grid;gap:2px;text-align:center;margin:0}
.stMain .pr-travel a,.stMain .pr-travel a:visited{display:flex;align-items:center;justify-content:center;text-decoration:none;text-align:center;width:100%;min-height:44px;font-size:.86rem;padding:5px;border-radius:12px;font-weight:650}
.stMain .pr-travel .pr-walk{color:#0f5132;background:#edf6ed;border:1px solid #daeadb}
.stMain .pr-travel .pr-walk:hover{background:#dcf4e3}
.wege{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.wege a,.wege a:visited{display:grid;place-items:center;text-align:center;padding:8px;font-size:.9rem;font-weight:700;color:#0f5132;text-decoration:none}
.wege a:first-child{background:#eaf1f8;color:#16416a;border-color:#dbe7f3}
.stMain .stAlert{overflow:hidden}
.stMain .stAlert [data-baseweb="notification"]{border:0;border-radius:16px}
@media(max-width:500px){
.stMain .block-container{padding:.75rem .7rem 4rem}
.stMain :is(.st-key-searchbox,.st-key-mast,[class*="st-key-panel"]){padding:.95rem}
.pr-hero p{font-size:.91rem;max-width:62%}
.pr-art{top:48%;right:-4%}
.stMain .st-key-schnell button{padding:.25rem .57rem;min-height:40px}
.stMain .st-key-schnell button p{font-size:.81rem}
.pr-card strong{font-size:1.55rem}
}
@media(max-width:350px){.pr-art{width:32%;top:67%}.pr-hero p{max-width:70%}}
@media(prefers-reduced-motion:reduce){.stMain button[kind],.wege a{transition:none!important;transform:none!important}}

.stMain [data-testid="stCaptionContainer"],.stMain [data-testid="stCaptionContainer"] p,.stMain .stCaptionContainer p{color:#54695d!important;opacity:1}
.stMain .st-key-mast .pr-hero h1{margin-top:0;padding:0!important}
.stMain [class*="st-key-panel"] .pr-card small:empty{display:none}
.stMain .st-key-schnell button [data-testid="stIconMaterial"]{font-size:1.04rem}
.stMain .st-key-schnell button{gap:.32rem}
.stMain [data-testid="stVerticalBlock"]:has(>.st-key-mast){gap:.8rem}
.stMain .st-key-mast .pr-art{display:block}
.stMain .st-key-mast .pr-icon{display:block}

.st-key-pr_results{scroll-margin-top:15px}

.stMain .st-key-mast.st-key-mast{gap:.42rem}
.stMain .st-key-searchbox.st-key-searchbox{gap:.62rem}
.stMain [data-testid="stExpander"] summary p{font-weight:620}
@media(min-width:370px) and (max-width:475px){
.stMain .st-key-schnell button{min-height:42px}
.stMain .st-key-schnell{gap:.48rem}
}
</style>
""")
    with st.container(key="mast"):
        st.html("""<div class="pr-hero">
<h1><img alt="" class="pr-icon" src="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA0OCA0OCIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjMGY1MTMyIiBzdHJva2Utd2lkdGg9IjMuMyIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIiBhcmlhLWhpZGRlbj0idHJ1ZSI+PGNpcmNsZSBjeD0iMjQiIGN5PSIyNCIgcj0iMjAiLz48Y2lyY2xlIGN4PSIyNCIgY3k9IjI0IiByPSIxMiIvPjxwYXRoIGQ9Ik0yNCAyNEwzOSA5Ii8+PGNpcmNsZSBjeD0iMjQiIGN5PSIyNCIgcj0iMyIgZmlsbD0iIzBmNTEzMiIvPjxjaXJjbGUgY3g9IjM1IiBjeT0iMTMiIHI9IjUiIHN0cm9rZT0iI2U1ZjNkZiIgc3Ryb2tlLXdpZHRoPSIyIiBmaWxsPSIjZjU5ZTBiIi8+PC9zdmc+"><div>Preisradar 3.0<span>Deutschland</span></div></h1>
<p>Dein Spar- &amp; Haushalts-Gehirn · Preise vergleichen, Wege planen, günstig kochen</p>
<img alt="" class="pr-art" src="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIGNsYXNzPSJwci1hcnQiIHZpZXdCb3g9IjAgMCAyNDAgMjEwIiBhcmlhLWhpZGRlbj0idHJ1ZSI+CjxjaXJjbGUgY3g9IjEyMiIgY3k9IjEwNiIgcj0iOTAiIGZpbGw9IiNmOWVhYmMiLz4KPGcgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjZmZmOWU2IiBzdHJva2Utd2lkdGg9IjIiPjxjaXJjbGUgY3g9IjEyMiIgY3k9IjEwNiIgcj0iNjkiLz48Y2lyY2xlIGN4PSIxMjIiIGN5PSIxMDYiIHI9IjgxIi8+PC9nPgo8ZWxsaXBzZSBjeD0iMTIzIiBjeT0iMTg3IiByeD0iOTAiIHJ5PSIxMCIgZmlsbD0iIzFiNjI0MCIgb3BhY2l0eT0iLjEzIi8+CjxnIHRyYW5zZm9ybT0icm90YXRlKC0yMyA4MCAxMTApIj48cmVjdCB4PSI1NyIgeT0iMTIiIHdpZHRoPSIzNiIgaGVpZ2h0PSIxMzIiIHJ4PSIxOCIgZmlsbD0iI2NjNzkyZSIvPjxyZWN0IHg9IjU3IiB5PSIxMiIgd2lkdGg9IjMxIiBoZWlnaHQ9IjEyOSIgcng9IjE1IiBmaWxsPSIjZjdhZDQzIi8+PHBhdGggZD0iTTYwIDQyTDc4IDMyTTYwIDY0TDc5IDU0TTYwIDg2TDc5IDc2IiBzdHJva2U9IiNmZmUwYTIiIHN0cm9rZS13aWR0aD0iNyIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIi8+PC9nPgo8ZyB0cmFuc2Zvcm09InJvdGF0ZSgxMiAxNDcgODApIj48cGF0aCBkPSJNMTIxIDYxTDEzNCA0MEgxNjhMMTgxIDYxVjEzOEgxMjFaIiBmaWxsPSIjZmZmZGYzIi8+PHBhdGggZD0iTTE1NSA2MUwxNjggNDBMMTgxIDYxVjEzOEgxNTVaIiBmaWxsPSIjYThkN2NlIi8+PHBhdGggZD0iTTEzMiA0MFYzMUgxNjlWNDBaIiBmaWxsPSIjMjQ2OThiIi8+PHBhdGggZD0iTTEyMSA3MEgxNTVWMTAySDEyMVoiIGZpbGw9IiM0OThjYTkiLz48cGF0aCBkPSJNMTM3IDc0UTEyMCA5NCAxMzcgOTVRMTU0IDk0IDEzNyA3NCIgZmlsbD0id2hpdGUiLz48L2c+CjxwYXRoIGQ9Ik0xNTcgMTI4UTE0OSA2MyAyMTcgNTBRMjI0IDEwNCAxNTcgMTI4IiBmaWxsPSIjMjY3NjRkIi8+PHBhdGggZD0iTTE2MCAxMjFMMjA2IDY2IiBzdHJva2U9IiM5Y2M1N2MiIHN0cm9rZS13aWR0aD0iMyIvPjxwYXRoIGQ9Ik0xNjYgMTIyUTE5MiA3NyAyMjYgOTJRMjExIDEyNSAxNjYgMTIyIiBmaWxsPSIjODNiOTRhIi8+CjxjaXJjbGUgY3g9IjEwMyIgY3k9Ijk1IiByPSIyNiIgZmlsbD0iI2VmNjA0MSIvPjxwYXRoIGQ9Ik0xMDMgNzRRMTAxIDU2IDg1IDU3UTg4IDczIDEwMyA3NE0xMDMgNzRRMTEwIDU0IDEyNSA2M1ExMTYgNzYgMTAzIDc0IiBmaWxsPSIjMTA1MTNiIi8+CjxwYXRoIGQ9Ik00OCAxMDJIMTk1TDE3OCAxODRRMTc1IDE5MCAxNjcgMTkwSDc3UTY3IDE5MCA2NSAxODFaIiBmaWxsPSIjMTI2YzQ4Ii8+PHBhdGggZD0iTTQ4IDEwMkgxNjNMMTUxIDE5MEg3NVE2NyAxOTAgNjUgMTgxWiIgZmlsbD0iIzIxOTI1ZSIvPgo8cmVjdCB4PSI0MyIgeT0iMTAxIiB3aWR0aD0iMTU3IiBoZWlnaHQ9IjEzIiByeD0iNiIgZmlsbD0iIzBjNTEzOSIvPgo8cGF0aCBkPSJNNzUgMTEwUTc1IDE2OCAxMDYgMTY4VDEzNyAxMTAiIGZpbGw9Im5vbmUiIHN0cm9rZT0iI2ZmZTZhYSIgc3Ryb2tlLXdpZHRoPSI4IiBzdHJva2UtbGluZWNhcD0icm91bmQiLz4KPGNpcmNsZSBjeD0iMTc3IiBjeT0iMTQ4IiByPSIyNiIgZmlsbD0iI2ZmYjUzNCIgc3Ryb2tlPSIjZmZmM2NmIiBzdHJva2Utd2lkdGg9IjQiLz48cGF0aCBkPSJNMTY5IDE1NkwxODUgMTQwTTE2OSAxNDFoLjFNMTg1IDE1NWguMSIgc3Ryb2tlPSIjODA0MjEzIiBzdHJva2Utd2lkdGg9IjUiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIvPgo8cGF0aCBkPSJNMjcgOTJsMyA5IDkgMy05IDMtMyA5LTMtOS05LTMgOS0zWk0xOTYgMThsMyA4IDggMy04IDMtMyA4LTMtOC04LTMgOC0zWiIgZmlsbD0iI2VmYTIxZCIvPgo8L3N2Zz4="></div>
""")
        branding()
        with st.container(key="location_init", gap=None):
            gps_start()
        start = standortwahl(db)
    # Auch während der Schnellwahl sollen Häkchen der ursprünglichen Liste erhalten bleiben.
    for saved_key in list(st.session_state):
        if saved_key.startswith("korb_"):
            st.session_state[saved_key] = st.session_state[saved_key]
    gauge = st.empty()
    search_slot = st.container()
    locations = st.container()
    prospekte = st.container()
    results = st.container(key="pr_results")
    tools = st.container()
    with locations:
        umkreis(start)
    with tools:
        if st.session_state.city:
            autostart(db, st.session_state.city)
        smartphone()
    with prospekte:
        upload(db, heute)
    with search_slot, st.container(key="searchbox"):
        st.session_state.setdefault("zettel", "")
        quick_start()
        liste = st.text_area(
            "Ein Artikel pro Zeile",
            key="zettel",
            on_change=edit_list,
            height=102,
            placeholder="Ein Artikel pro Zeile …",
            label_visibility="collapsed",
        )
        echt = db.execute(
            """SELECT 1 FROM angebote WHERE art NOT IN ('Bestand','Beispiel')
            AND ? BETWEEN gueltig_von AND gueltig_bis AND region=? LIMIT 1""",
            (heute.isoformat(), city_key(st.session_state.city)),
        ).fetchone()
        optionen = ["Mit Beispielen und Bestand", "Web und PDF", "Nur PDF"]
        if "preise" not in st.session_state:
            st.session_state.preise = optionen[1 if echt else 0]
        st.button(
            "Jetzt beste Preise entdecken",
            type="primary",
            key="discover",
            icon=":material/search:",
            width="stretch",
            on_click=jump_to_prices,
        )
        with st.expander(
            "Preisquellen · " + st.session_state.preise, icon=":material/tune:"
        ):
            auswahl = st.selectbox(
                "Preise", optionen, key="preise", on_change=filter_gewaehlt
            )
            st.caption("Eigenmarkenpreise sind Richtwerte. Beispiele sind fiktiv.")
    with results:
        einkauf(db, heute, start, liste, auswahl, gauge)
        if liste.strip() or st.session_state.get("browse") == 5:
            partner_cards(liste, st.session_state.get("browse") == 5)
        else:
            st.info("Wähle oben einen Vorschlag oder gib einen Artikel ein.")
    if token := st.session_state.pop("scroll_results", None):
        scroll = st.components.v2.component(
            "price_scroll",
            html="<span hidden></span>",
            js="""
        export default function({data}){
            if (window.prLastScroll === data) return;
            window.prLastScroll=data;
            requestAnimationFrame(()=>document.querySelector(data.startsWith('back')?'.st-key-searchbox':'.st-key-pr_results')?.scrollIntoView({
                behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth',block:'start'
            }));
        }""",
        )
        scroll(data=token, key="jump")
    st.caption(
        "Je Zeile ein Packungspreis. Beispiele sind fiktiv. Google Maps startet mit Fußweg. Offline-Auszüge Berlin, Hamburg, München und Köln via [BBBike](https://download.bbbike.org/osm/bbbike/). "
        "Stadt Köln (DL-DE-Zero 2.0) · [© OpenStreetMap](https://www.openstreetmap.org/copyright)"
    )
    legal_footer()


if __name__ == "__main__":
    st.set_page_config(page_title="Preisradar", page_icon=io.BytesIO(LOGO))
    with closing(sqlite3.connect(DB, timeout=15)) as db:
        db.row_factory = sqlite3.Row
        main(db)
