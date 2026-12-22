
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
