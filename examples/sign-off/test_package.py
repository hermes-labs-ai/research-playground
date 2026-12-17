import io
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from build import ASSETS, PACKAGE, build


class PackageTest(unittest.TestCase):
    def test_archive_is_current(self):
        stream = io.BytesIO()
        build(stream)
        self.assertEqual(stream.getvalue(), PACKAGE.read_bytes())

    def test_manifest(self):
        with ZipFile(PACKAGE) as archive:
            self.assertCountEqual(archive.namelist(), ["imsmanifest.xml", *ASSETS])
            root = ET.fromstring(archive.read("imsmanifest.xml"))
            cp = "{http://www.imsproject.org/xsd/imscp_rootv1p1p2}"
            adl = "{http://www.adlnet.org/xsd/adlcp_rootv1p2}"
            self.assertEqual(root.findtext(f"{cp}metadata/{cp}schemaversion"), "1.2")
            orgs = root.find(cp + "organizations")
            org, = orgs.findall(cp + "organization")
            self.assertEqual(orgs.get("default"), org.get("identifier"))
            item, = org.findall(cp + "item")
            resource, = root.findall(f"{cp}resources/{cp}resource")
            self.assertEqual(item.get("identifierref"), resource.get("identifier"))
            self.assertEqual(resource.get(adl + "scormtype"), "sco")
            self.assertEqual(resource.get("href"), "index.html")
            self.assertCountEqual([x.get("href") for x in resource.findall(cp + "file")], ASSETS)
            for asset in ASSETS:
                self.assertNotIn(b"https://", archive.read(asset))
