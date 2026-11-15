import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from csv_exporter import CsvMetricStore
from cmsit_csv.history import collect_history, create_backfill, write_openmetrics


class CsvMetricStoreTest(unittest.TestCase):
    def test_reads_unified_monitoring_csv_without_lpgbt(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "physics_27_20260811_120000.active.csv"
            path.write_text(
                "board,optical,portcard_id,lpgbt_efuse,hybrid,chip,module_id,chip_efuse,date,time,VINA_value,VINA__error\n"
                "0,1,-1,-1,1,0,MODULE-1,46929,2026-08-11,12:00:00,1.25,0.05\n",
                encoding="utf-8",
            )
            store = CsvMetricStore(Path(directory), {}, stale_seconds=0)
            store.scan()
            rendered = store.render()
            self.assertIn('portcard_id="-1",lpgbt_efuse="-1"', rendered)
            self.assertIn('module_id="MODULE-1",chip_efuse="46929"', rendered)
            self.assertIn('register="VINA",unit="V"} 1.25', rendered)
            self.assertIn('cmsit_monitor_error{', rendered)

    def test_reads_unified_lpgbt_values(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "physics_27_20260811_120000.active.csv"
            path.write_text(
                "board,optical,portcard_id,lpgbt_efuse,hybrid,chip,module_id,chip_efuse,date,time,LPGBT_TEMP_value,LPGBT_TEMP__error\n"
                "0,1,PAC082,0x12345678,1,0,MODULE-1,46929,2026-08-11,12:00:00,31.5,\n",
                encoding="utf-8",
            )
            store = CsvMetricStore(Path(directory), {}, stale_seconds=0)
            store.scan()
            rendered = store.render()
            self.assertIn('portcard_id="PAC082",lpgbt_efuse="0x12345678"', rendered)
            self.assertIn('register="LPGBT_TEMP"', rendered)

    def test_reads_lpgbt_only_unified_row(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "physics_27_20260811_120000.active.csv"
            path.write_text(
                "board,optical,portcard_id,lpgbt_efuse,hybrid,chip,module_id,chip_efuse,date,time,LPGBT_TEMP_value\n"
                "0,1,PAC082,0x12345678,-1,-1,-1,-1,2026-08-11,12:00:00,31.5\n",
                encoding="utf-8",
            )
            store = CsvMetricStore(Path(directory), {}, stale_seconds=0)
            store.scan()
            rendered = store.render()
            self.assertIn('hybrid="-1",chip="-1",module_id="-1",chip_efuse="-1"', rendered)
            self.assertIn('register="LPGBT_TEMP",unit="C"} 31.5', rendered)

    def test_render_stamps_samples_with_their_own_read_time_not_scrape_time(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "physics_27_20260811_120000.active.csv"
            path.write_text(
                "board,optical,portcard_id,lpgbt_efuse,hybrid,chip,module_id,chip_efuse,date,time,VINA_value\n"
                "0,1,-1,-1,1,0,MODULE-1,46929,2026-08-11,12:00:00,1.25\n",
                encoding="utf-8",
            )
            store = CsvMetricStore(Path(directory), {}, stale_seconds=0)
            store.scan()
            expected_ms = round(datetime(2026, 8, 11, 12, 0, tzinfo=timezone.utc).timestamp() * 1000)
            first = store.render()
            self.assertIn(f'register="VINA",unit="V"}} 1.25 {expected_ms}', first)

            second = store.render()
            self.assertEqual(first, second)

    def test_render_drops_metric_once_it_goes_stale(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "physics_27_20260811_120000.active.csv"
            now = datetime.now(timezone.utc)
            path.write_text(
                "board,optical,portcard_id,lpgbt_efuse,hybrid,chip,module_id,chip_efuse,date,time,VINA_value\n"
                f"0,1,-1,-1,1,0,MODULE-1,46929,{now:%Y-%m-%d},{now:%H:%M:%S},1.25\n",
                encoding="utf-8",
            )
            store = CsvMetricStore(Path(directory), {}, stale_seconds=10)
            store.scan()
            self.assertIn('register="VINA"', store.render())

            key = next(iter(store.metrics["monitoring_value"]))
            value, _, unit = store.metrics["monitoring_value"][key]
            store.metrics["monitoring_value"][key] = (value, time.time() - 11, unit)
            self.assertNotIn('register="VINA"', store.render())

    def test_historical_import_preserves_utc_and_multiple_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            header = "board,optical,portcard_id,lpgbt_efuse,hybrid,chip,module_id,chip_efuse,date,time,VINA_value\n"
            (root / "a.csv").write_text(header + "0,1,-1,-1,1,0,M,1,2026-08-11,12:00:00,1.2\n", encoding="utf-8")
            (root / "b.csv").write_text(header + "0,1,-1,-1,1,1,M,2,2026-08-11,12:01:00,1.3\n", encoding="utf-8")
            files, samples = collect_history((root,), {})
            self.assertEqual(len(files), 2)
            self.assertEqual(len(samples), 2)
            output = root / "history.openmetrics"
            write_openmetrics(output, samples)
            rendered = output.read_text(encoding="utf-8")
            expected = datetime(2026, 8, 11, 12, 0, tzinfo=timezone.utc).timestamp()
            self.assertIn(f" {expected:.3f}", rendered)
            self.assertTrue(rendered.endswith("# EOF\n"))

    def test_backfill_invokes_promtool_with_staged_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "old.csv"
            source.write_text(
                "board,optical,hybrid,chip,efuse,module,date,time,VINA\n"
                "0,0,0,0,1,M,2026-08-11,12:00:00,1.0\n",
                encoding="utf-8",
            )
            promtool = root / "promtool"
            promtool.write_text("", encoding="utf-8")
            with patch("cmsit_csv.history.subprocess.run") as run:
                stage, count = create_backfill((source,), {}, root / "backfill", promtool)
            self.assertEqual(count, 1)
            self.assertTrue((stage / "monitoring.openmetrics").is_file())
            run.assert_called_once_with(
                [str(promtool.resolve()), "tsdb", "create-blocks-from", "openmetrics", str(stage / "monitoring.openmetrics"), str(stage / "blocks")],
                check=True,
            )

    def test_reads_corrected_physical_virtual_and_error_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "physics_27_20260811_120000.csv"
            path.write_text(
                "board,optical,hybrid,chip,efuse,module,date,time,VINA,VINA__error,HEADROOM_A\n"
                "0,0,0,2,707217,E4-1069,2026-08-11,12:00:00,1.25,0.05,0.91\n",
                encoding="utf-8",
            )
            store = CsvMetricStore(Path(directory), {"HEADROOM_A": ""}, stale_seconds=0)
            store.scan()
            rendered = store.render()
            self.assertIn('register="VINA",unit="V"} 1.25', rendered)
            self.assertIn('module="E4-1069"', rendered)
            self.assertIn('cmsit_monitor_error{', rendered)
            self.assertIn('register="HEADROOM_A",unit=""} 0.91', rendered)

    def test_reads_current_long_format_monitoring_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "RealtimeMonitor_21_20260916_094513.active.csv"
            path.write_text(
                "board,optical,portcard_id,lpgbt_efuse,hybrid,chip,module_id,chip_efuse,date,time,register,value,error,unit\n"
                "0,1,56044-PAC046,0x52AE68FD,1,0,ITMOD-B1p-L4K-002-030,46929,2026-09-16,09:45:16,ANA_IN_CURR,1084833.24051,,uA\n"
                "0,1,56044-PAC046,0x52AE68FD,1,-1,ITMOD-B1p-L4K-002-030,-1,2026-09-16,09:45:16,ANALOG_CONSUMPTION,53.0395082794,,%\n",
                encoding="utf-8",
            )
            store = CsvMetricStore(Path(directory), {}, stale_seconds=0)
            store.scan()
            rendered = store.render()
            self.assertIn('chip="0",module_id="ITMOD-B1p-L4K-002-030",chip_efuse="46929"', rendered)
            self.assertIn('register="ANA_IN_CURR",unit="uA"} 1084833.24051', rendered)
            self.assertIn('chip="-1",module_id="ITMOD-B1p-L4K-002-030",chip_efuse="-1"', rendered)
            self.assertIn('register="ANALOG_CONSUMPTION",unit="%"} 53.0395082794', rendered)
            self.assertIn('cmsit_monitor_last_update_seconds{', rendered)

    def test_reads_current_long_format_error_column(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "RealtimeMonitor_21_20260916_094513.active.csv"
            path.write_text(
                "board,optical,portcard_id,lpgbt_efuse,hybrid,chip,module_id,chip_efuse,date,time,register,value,error,unit\n"
                "0,1,56044-PAC046,0x52AE68FD,1,0,ITMOD-B1p-L4K-002-030,46929,2026-09-16,09:45:16,VINA,1.25,0.05,V\n",
                encoding="utf-8",
            )
            store = CsvMetricStore(Path(directory), {}, stale_seconds=0)
            store.scan()
            rendered = store.render()
            self.assertIn('register="VINA",unit="V"} 1.25', rendered)
            self.assertIn('cmsit_monitor_error{', rendered)
            self.assertIn('register="VINA",unit="V"} 0.05', rendered)

    def test_incremental_scan_uses_latest_row(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "realtimemonitor_20260811_120000.csv"
            path.write_text("board,optical,hybrid,chip,efuse,module,date,time,VINA\n0,0,0,0,1,M,2026-08-11,12:00:00,1.0\n", encoding="utf-8")
            store = CsvMetricStore(Path(directory), {}, stale_seconds=0)
            store.scan()
            with path.open("a", encoding="utf-8") as output:
                output.write("0,0,0,0,1,M,2026-08-11,12:00:01,1.1\n")
            store.scan()
            self.assertIn('register="VINA",unit="V"} 1.1', store.render())

    def test_reads_lpgbt_stream_with_separate_metric(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "physics_27_20260811_120000_lpgbt.active.csv"
            path.write_text(
                "board,optical,lpgbt,lpgbt_efuse,portcard_efuse,date,time,TEMP\n"
                "0,1,0,12345,PAC082,2026-08-11,12:00:00,31.5\n",
                encoding="utf-8",
            )
            store = CsvMetricStore(Path(directory), {}, stale_seconds=0)
            store.scan()
            rendered = store.render()
            self.assertIn("cmsit_lpgbt_monitor_value{", rendered)
            self.assertIn('lpgbt_efuse="12345"', rendered)
            self.assertIn('portcard_efuse="PAC082"', rendered)

    def test_ready_file_is_archived_only_after_confirmed_scrapes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "physics_27_20260811_120000.ready.csv"
            path.write_text("board,optical,hybrid,chip,efuse,module,date,time,VINA\n0,0,0,0,1,M,2026-08-11,12:00:00,1.0\n", encoding="utf-8")
            store = CsvMetricStore(root, {}, cleanup_mode="archive_after_ack", minimum_confirmations=2, prometheus_url="http://prometheus")
            store._prometheus_generation = lambda: (store.generation, 1.0)
            store.scan()
            self.assertTrue(path.exists())
            store._prometheus_generation = lambda: (store.generation, 2.0)
            store.scan()
            self.assertFalse(path.exists())
            self.assertTrue((root / "archive" / path.name).exists())

    def test_active_file_is_never_archived(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "physics_27_20260811_120000.active.csv"
            path.write_text("board,optical,hybrid,chip,efuse,module,date,time,VINA\n0,0,0,0,1,M,2026-08-11,12:00:00,1.0\n", encoding="utf-8")
            store = CsvMetricStore(root, {}, cleanup_mode="archive_after_ack", minimum_confirmations=1, prometheus_url="http://prometheus")
            store._prometheus_generation = lambda: (999, 1.0)
            store.scan()
            self.assertTrue(path.exists())


if __name__ == "__main__":
    unittest.main()
