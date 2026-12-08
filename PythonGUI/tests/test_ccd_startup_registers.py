"""Execute production StartTiming() against mapped registers, with DMA/ADC stubs.

This verifies configuration writes and trigger routing, not peripheral timing.
"""
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[2]
FIRMWARE = ROOT / "CCD-Driver-Code/STM32F411_Basic"


class StartupRegisterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import unicorn
            from unicorn import arm_const
        except ImportError:
            raise unittest.SkipTest("Unicorn is required for register-level startup checks.")
        cc = os.environ.get("ARM_GCC") or next(Path("C:/ST").glob("**/tools/bin/arm-none-eabi-gcc.exe"), None)
        if not cc:
            raise unittest.SkipTest("Set ARM_GCC to arm-none-eabi-gcc.")
        cc = Path(cc)
        cls.directory = tempfile.TemporaryDirectory()
        output = Path(cls.directory.name)
        source = output / "startup.c"
        source.write_text('''#define main firmware_main
#include "main.c"
#undef main
HAL_StatusTypeDef __wrap_HAL_DMA_Abort(DMA_HandleTypeDef *h) { return HAL_OK; }
HAL_StatusTypeDef __wrap_HAL_DMA_Init(DMA_HandleTypeDef *h) { return HAL_OK; }
HAL_StatusTypeDef __wrap_HAL_DMA_Start_IT(DMA_HandleTypeDef *h, uint32_t s, uint32_t d, uint32_t n) { return HAL_OK; }
void configure(uint32_t us) {
  if (us == 0U || us == 1U) {
    uint32_t ids[4] = {3U, 1U, 4U, 2U};
    for (uint32_t i=0; i<4; ++i) {
      ccd_frame_slots[i].ready = 1U;
      ccd_frame_slots[i].packet.header.frame_id = us ? i - 2U : ids[i];
    }
    uint32_t order=0U;
    for (uint32_t i=0; i<4; ++i) {
      int32_t slot = FindNextReadyFrameSlot();
      order |= (slot + 1U) << (i*4U);
      ReleaseFrameSlot(slot);
    }
    TIM1->CNT = order;
    return;
  }
  htim1.Instance = TIM1; htim2.Instance = TIM2;
  htim3.Instance = TIM3; htim4.Instance = TIM4;
  hadc1.Instance = ADC1;
  TIM1->ARR = CCD_MASTER_PERIOD_TICKS - 1U;
  TIM1->CCR1 = CCD_MASTER_HIGH_TICKS;
  TIM2->CCER = TIM_CCER_CC1E;
  StartTiming(us);
}
#include "firmware_acquisition_probes.inc"
''')
        includes = ("Core/Inc", "Core/Src", "Drivers/STM32F4xx_HAL_Driver/Inc",
                    "Drivers/CMSIS/Device/ST/STM32F4xx/Include", "Drivers/CMSIS/Include",
                    "USB_DEVICE/App", "USB_DEVICE/Target",
                    "Middlewares/ST/STM32_USB_Device_Library/Core/Inc",
                    "Middlewares/ST/STM32_USB_Device_Library/Class/CDC/Inc")
        elf = output / "startup.elf"
        args = [str(cc), "-O0", "-mcpu=cortex-m4", "-mthumb", "-mfpu=fpv4-sp-d16", "-mfloat-abi=hard",
                "-DUSE_HAL_DRIVER", "-DSTM32F411xE", "-ffunction-sections", "-fdata-sections", "-nostdlib",
                "-Wl,--gc-sections", "-Wl,-Ttext=0x10000", "-Wl,-Tdata=0x20000000", "-Wl,-e,configure"]
        args += ["-I" + str(FIRMWARE / p) for p in includes]
        args += ["-I" + str(Path(__file__).parent)]
        for probe in ("clock", "peripherals", "dma", "slots", "rearm", "stop", "transmit", "frame_ids"):
            args.append("-Wl,-u,probe_" + probe)
        args += ["-Wl,--wrap=" + name for name in ("snprintf", "HAL_ADC_Stop_DMA", "HAL_ADC_Start_DMA", "HAL_DMA_Abort",
                                                  "HAL_DMA_Init", "HAL_DMA_Start_IT")]
        args += [str(source), str(FIRMWARE / "Core/Src/stm32f4xx_hal_msp.c"),
                 str(FIRMWARE / "USB_DEVICE/Target/usbd_conf.c"),
                 str(FIRMWARE / "Drivers/STM32F4xx_HAL_Driver/Src/stm32f4xx_hal_gpio.c"),
                 str(FIRMWARE / "Drivers/STM32F4xx_HAL_Driver/Src/stm32f4xx_hal_tim_ex.c"),
                 str(FIRMWARE / "Drivers/STM32F4xx_HAL_Driver/Src/stm32f4xx_hal_tim.c"),
                 str(FIRMWARE / "Drivers/STM32F4xx_HAL_Driver/Src/stm32f4xx_hal_cortex.c"),
                 "-lc", "-lgcc", "-o", str(elf)]
        result = subprocess.run(args, capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(result.stderr)
        symbols = subprocess.check_output([str(cc.with_name("arm-none-eabi-nm" + cc.suffix)), str(elf)], text=True)
        cls.entry = int(next(s.split()[0] for s in symbols.splitlines() if s.endswith(" configure")), 16)
        cls.symbols = {fields[2]: int(fields[0], 16) for line in symbols.splitlines()
                       if len(fields := line.split()) == 3}
        cls.elf = elf.read_bytes()
        cls.unicorn, cls.reg = unicorn, arm_const

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "directory"):
            cls.directory.cleanup()

    def read(self, address):
        return struct.unpack("<I", self.uc.mem_read(address, 4))[0]

    def load_image(self):
        u = self.unicorn
        self.uc = u.Uc(u.UC_ARCH_ARM, u.UC_MODE_THUMB | u.UC_MODE_MCLASS)
        self.uc.mem_map(0, 0x20000)
        self.uc.mem_map(0x20000000, 0x20000)
        self.uc.mem_map(0x40000000, 0x30000)
        self.uc.mem_map(0xE0000000, 0x10000)
        phoff = struct.unpack_from("<I", self.elf, 28)[0]
        phsize, phcount = struct.unpack_from("<HH", self.elf, 42)
        for i in range(phcount):
            kind, offset, address, _, size, _, _, _ = struct.unpack_from("<8I", self.elf, phoff + i * phsize)
            if kind == 1 and size:
                self.uc.mem_write(address, self.elf[offset:offset + size])

    def call(self, address, argument):
        self.uc.reg_write(self.reg.UC_ARM_REG_SP, 0x2001FFF0)
        self.uc.reg_write(self.reg.UC_ARM_REG_R0, argument)
        self.uc.reg_write(self.reg.UC_ARM_REG_LR, 0x1F001)
        self.uc.emu_start(address | 1, 0x1F000, count=1000000)
        self.assertEqual(self.uc.reg_read(self.reg.UC_ARM_REG_PC), 0x1F000)

    def probe(self, name, argument=0):
        self.load_image()
        self.call(self.symbols["probe_" + name], argument)
        return struct.unpack("<16I", self.uc.mem_read(self.symbols["observations"], 64))

    def test_hse_pll_and_bus_clock_configuration(self):
        self.assertEqual(self.probe("clock")[:6], (1, 96_000_000, 1, 1, 1, 1))

    def test_adc_aperture_and_dma_stream_configuration(self):
        self.assertEqual(self.probe("peripherals")[:5], (1, 1, 1, 1, 1))

    def test_acquisition_interrupts_preempt_usb(self):
        dma, timer, usb = self.probe("peripherals")[5:8]
        self.assertLess(dma, usb)
        self.assertLess(timer, usb)

    def test_dma_transfer_and_first_frame_discard_then_publish(self):
        exposure, count, address, correct_slot, first_ready, timer, adc, second_ready, fault = self.probe("dma")[:9]
        self.assertEqual(exposure, 100)
        self.assertEqual(count, 3694)
        self.assertTrue(0x20000000 <= address <= 0x20020000 - 2 * count)
        self.assertEqual(correct_slot, 1)
        self.assertEqual((first_ready, timer, adc, second_ready, fault), (0, 0, 0, 1, 0))

    def test_dma_irq_rejects_adc_overrun_and_dma_transfer_error(self):
        for error in (1, 2):
            with self.subTest(error=error):
                self.assertEqual(self.probe("dma", error)[5:9], (0, 0, 0, 1))

    def test_frame_slots_preserve_inflight_data_and_count_skipped_capture(self):
        self.assertEqual(self.probe("slots")[:8], (1, 2, 3, 4, 0, 1, 19, 4))

    def test_idle_deadline_and_completed_frame_gate_reconfiguration(self):
        self.assertEqual(self.probe("rearm")[:7], (0, 1, 0, 1, 100, 200, 0))

    def test_physical_frame_counter_wraps_at_32_bits(self):
        self.assertEqual(self.probe("frame_ids")[:3], (0xffffffff, 0, 1))

    def test_timing_fault_shutdown_stops_four_timers_and_adc_dma(self):
        self.assertEqual(self.probe("stop")[:4], (1, 0, 1, 0))

    def test_emitted_packet_header_order_crc_and_usb_wait_deadline(self):
        for accepted in (0, 1):
            with self.subTest(endpoint_accepted=accepted):
                timed_out, ticks, size, address = self.probe("transmit", accepted)[:4]
                self.assertEqual(timed_out, 1)
                # HAL tick advances once per read; setup and the second wait add up to three reads.
                self.assertTrue(20 <= ticks <= 23)
                self.assertEqual(size, 7424)
                packet = self.uc.mem_read(address, size)
                self.assertEqual(struct.unpack_from("<4sBBHIHHHHIII", packet),
                                 (b"CCD1", 3, 1, 0, 0xfffffffe, 3694, 32, 3648, 1, 7388, 100, 0x10002))
                self.assertEqual(struct.unpack_from("<3648H", packet, 32 + 32 * 2), tuple(range(32, 3680)))
                self.assertEqual(struct.unpack_from("<I", packet, size - 4)[0], zlib.crc32(packet[:-4]))

    def test_real_startup_polarity_phase_and_independent_trigger_routing(self):
        for us in (0, 1, 10, 8000, 8001, 32001, 5_000_000):
            with self.subTest(integration_us=us):
                u = self.unicorn
                self.load_image()
                reloads = []
                def record_reload(uc, access, address, size, value, user_data):
                    if address in (0x40000414, 0x40000814):
                        timer = address - 0x14
                        reloads.append((timer, self.read(timer + 0x2C), self.read(timer + 0x34)))
                self.uc.hook_add(u.UC_HOOK_MEM_WRITE, record_reload)
                self.call(self.entry, us)
                tim1, tim2, tim3, tim4 = 0x40010000, 0x40000000, 0x40000400, 0x40000800
                if us in (0, 1):
                    self.assertEqual(self.read(tim1 + 0x24), 0x4321 if us else 0x3142)
                    continue
                self.assertEqual(self.read(tim1 + 0x24), 36)  # Phase seed: MCU low / detector high.
                self.assertEqual(self.read(tim1 + 0x20) & 3, 1)  # PA8 non-inverted, enabled.
                for timer in (tim3, tim4):
                    self.assertEqual(self.read(timer + 0x20) & 3, 3)  # Invert to cancel board U1.
                    self.assertEqual(self.read(timer + 0x08) & 0x77, 6)  # Trigger mode, ITR0=TIM1.
                self.assertEqual(self.read(tim2 + 0x08) & 0x77, 0x36)  # ADC starts from TIM4, SH does not.
                self.assertEqual(self.read(tim2 + 0x20) & 1, 0)  # No external ADC trigger output.
                self.assertEqual(self.read(tim2 + 0x24), 173)  # Seed for the advanced internal trigger.
                n = (us + 31999) // 32000 if us > 8000 else 1
                initial_sh_arr = (us // n) * 2 - 1
                self.assertEqual(self.read(tim3 + 0x24), initial_sh_arr)
                self.assertEqual(self.read(tim4 + 0x24), 0)
                self.assertIn((tim3, initial_sh_arr, 0 if n > 1 else 12), reloads)
                self.assertEqual(self.read(tim1 + 0x04) & 0x70, 0x10)  # One common enable trigger.
                self.assertEqual(self.read(tim3 + 0x28), 47)
                self.assertEqual(self.read(tim4 + 0x28), 47)
                self.assertEqual(self.read(tim3 + 0x34), 12)  # Fixed detector SH-high compare.
                self.assertEqual(self.read(tim1 + 0x2C), 47)
                self.assertEqual(self.read(tim1 + 0x34), 24)


if __name__ == "__main__":
    unittest.main()
