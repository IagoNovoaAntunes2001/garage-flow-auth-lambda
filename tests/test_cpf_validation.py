import unittest

from garage_flow_auth.cpf import is_valid_cpf


class CpfValidationTest(unittest.TestCase):
    def test_accepts_valid_unmasked_cpf(self):
        self.assertTrue(is_valid_cpf("52998224725"))
        self.assertTrue(is_valid_cpf("11144477735"))

    def test_rejects_wrong_checksum_format_mask_null_and_malicious_input(self):
        invalid_values = [
            "52998224726",
            "11111111111",
            "529.982.247-25",
            "5299822472",
            "529982247250",
            "abc98224725",
            "５２９９８２２４７２５",
            "52998224725\n",
            "52998224725;DROP TABLE customers",
            "",
            None,
            52998224725,
            ["52998224725"],
        ]
        for value in invalid_values:
            with self.subTest(value=value):
                self.assertFalse(is_valid_cpf(value))


if __name__ == "__main__":
    unittest.main()
