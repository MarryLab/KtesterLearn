import tempfile
import unittest
from pathlib import Path

from tools.execute_test import CoverageExtractor


JACOCO_XML = """<?xml version="1.0" encoding="UTF-8"?>
<report name="sample">
  <package name="org/example">
    <class name="org/example/Foo">
      <method name="run" desc="(Ljava/lang/String;I[I)V">
        <counter type="INSTRUCTION" missed="25" covered="75"/>
        <counter type="BRANCH" missed="1" covered="1"/>
      </method>
    </class>
  </package>
</report>
"""


class CoverageXmlTest(unittest.TestCase):
    def test_extracts_method_coverage_from_xml(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            xml_path = Path(temp_dir) / "jacoco.xml"
            xml_path.write_text(JACOCO_XML, encoding="utf-8")
            coverage = CoverageExtractor().extract_single_coverage_xml(
                str(xml_path),
                "org.example.Foo",
                "run(String, int, int[])",
            )
        self.assertEqual(coverage, (0.75, 0.5))

    def test_returns_none_for_unknown_method(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            xml_path = Path(temp_dir) / "jacoco.xml"
            xml_path.write_text(JACOCO_XML, encoding="utf-8")
            coverage = CoverageExtractor().extract_single_coverage_xml(
                str(xml_path),
                "org.example.Foo",
                "missing()",
            )
        self.assertIsNone(coverage)


if __name__ == "__main__":
    unittest.main()
