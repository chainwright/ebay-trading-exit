import os, subprocess, sys, tempfile, unittest
import ebay_trading_exit as e

class T(unittest.TestCase):
    def run_on(self, files):
        d = tempfile.mkdtemp()
        for n, t in files.items():
            p = os.path.join(d, n); os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as f: f.write(t)
        self.dir = d; return e.scan(d)
    HEAD = "<?php $h[] = 'X-EBAY-API-COMPATIBILITY-LEVEL: 967'; curl_setopt($c, CURLOPT_URL, 'https://api.ebay.com/ws/api.dll');"

    def test_plain_php_header_in_one_file_call_in_another(self):
        r = self.run_on({"lib/http.php": self.HEAD, "jobs/list.php": "<?php\n$verb = 'AddFixedPriceItem';\nebay_call($verb, $xml);"})
        self.assertEqual(r["calls"], {"AddFixedPriceItem": ["jobs/list.php:2"]})
    def test_call_name_header(self):
        self.assertIn("GetOrders", self.run_on({"a.php": "<?php $h[] = 'X-EBAY-API-CALL-NAME: GetOrders';"})["calls"])
    def test_header_built_from_two_strings(self):
        self.assertIn("GetOrders", self.run_on({"a.php": "<?php $h = array('X-EBAY-API-CALL-NAME' => 'GetOrders');"})["calls"])
    def test_xml_request(self):
        self.assertIn("ReviseItem", self.run_on({"a.php": self.HEAD, "b.xml": '<ReviseItemRequest xmlns="urn:ebay:apis:eBLBaseComponents">'})["calls"])
    def test_a_shopping_cart_is_not_ebay(self):
        r = self.run_on({"cart.php": "<?php $cart->addItem($p); class Cart { function AddItem() {} } $x = 'AddItem';"})
        self.assertEqual((r["calls"], r["post_order"]), ({}, {}))
    def test_a_cart_next_to_ebay_code_is_only_mentioned(self):
        r = self.run_on({"lib/http.php": self.HEAD, "cart.js": "log('AddItem')"})
        self.assertEqual(r["calls"], {}); self.assertIn("AddItem", r["unsure"])
    def test_longer_name_wins(self):
        r = self.run_on({"a.php": self.HEAD + "\n$v = 'AddItems'; $w = 'GetItemTransactions';"})
        self.assertEqual(set(r["calls"]), {"AddItems", "GetItemTransactions"})
    def test_python_sdk(self):
        self.assertIn("GetOrders", self.run_on({"a.py": "from ebaysdk.trading import Connection\napi.execute('GetOrders', {})"})["calls"])
    def test_php_sdk_method(self):
        self.assertIn("EndItem", self.run_on({"a.php": "<?php use \\DTS\\eBaySDK\\Trading\\Services;\n$r = $service->endItem($request);"})["calls"])
    def test_post_order(self):
        self.assertEqual(list(self.run_on({"a.js": "fetch('https://api.ebay.com/post-order/v2/return/search')"})["post_order"]), ["return"])
    def test_bundled_sdk_is_left_out(self):
        f = {f"ebat/{n}RequestType.php": f"<?php // {n}Request eBLBaseComponents" for n in list(e.CALLS)[:25]}
        r = self.run_on({**f, "app.php": "<?php $v = 'GetSellerList';"})
        self.assertEqual((r["sdk_files"], set(r["calls"])), (25, {"GetSellerList"}))
    def test_a_cron_script_without_an_extension(self):
        r = self.run_on({"bin/sync_orders": "#!/usr/bin/php\n<?php $h[] = 'X-EBAY-API-CALL-NAME: GetOrders';", "lib/ship.php5": self.HEAD + " $v = 'CompleteSale';"})
        self.assertEqual(set(r["calls"]), {"GetOrders", "CompleteSale"})
    def test_binary_and_huge_files(self):
        r = self.run_on({"a.php": self.HEAD, "blob": "\0X-EBAY-API-CALL-NAME: GetOrders", "big.json": "x" * (e.BIG + 1)})
        self.assertEqual(r["calls"], {}); self.assertEqual(len(r["unread"]), 1)
    def test_exit_codes(self):
        for text, code in (("<?php echo 1;", 0), (self.HEAD + " $v='EndItem';", 1), (self.HEAD + " $v='UploadSiteHostedPictures';", 2)):
            self.run_on({"a.php": text}); p = subprocess.run([sys.executable, "ebay_trading_exit.py", self.dir], capture_output=True, text=True)
            self.assertEqual(p.returncode, code, p.stdout + p.stderr)
    def test_odd_bytes_and_empty_files(self):
        r = self.run_on({"e.php": ""}); 
        with open(os.path.join(self.dir, "l.php"), "wb") as f: f.write(b"<?php // caf\xe9 X-EBAY-API-CALL-NAME: GetOrders")
        self.assertIn("GetOrders", e.scan(self.dir)["calls"])

if __name__ == "__main__": unittest.main()
