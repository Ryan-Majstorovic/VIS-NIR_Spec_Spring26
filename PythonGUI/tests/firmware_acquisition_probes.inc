/* Included by the Unicorn fixture after the production translation unit. */
static uint32_t dma_length, dma_buffer, stops, ticks, tx_size;
static uint8_t usb_accept;
uint32_t observations[16];

/* The probes observe controller state; no status string is transmitted by the fixture. */
int __wrap_snprintf(char *text, size_t size, const char *format, ...) {
    if (size) text[0] = '\0';
    return 0;
}

uint32_t HAL_ADC_GetError(ADC_HandleTypeDef *h) { return h->ErrorCode; }
uint32_t HAL_DMA_GetError(DMA_HandleTypeDef *h) { return h->ErrorCode; }
uint32_t HAL_GetTick(void) { return ticks++; }
uint8_t CDC_Transmit_FS(uint8_t *buf, uint16_t len) {
    tx_size = len;
    return usb_accept ? USBD_OK : USBD_BUSY;
}
uint8_t CDC_TxReady_FS(void) { return 0; }

HAL_StatusTypeDef __wrap_HAL_ADC_Stop_DMA(ADC_HandleTypeDef *h) { ++stops; return HAL_OK; }
HAL_StatusTypeDef __wrap_HAL_ADC_Start_DMA(ADC_HandleTypeDef *h, uint32_t *p, uint32_t n) {
    dma_buffer = (uint32_t)p;
    dma_length = n;
    return HAL_OK;
}
HAL_StatusTypeDef HAL_RCC_OscConfig(const RCC_OscInitTypeDef *osc) {
    observations[0] = osc->PLL.PLLSource == RCC_PLLSOURCE_HSE && osc->HSEState == RCC_HSE_ON;
    observations[1] = HSE_VALUE / osc->PLL.PLLM * osc->PLL.PLLN / osc->PLL.PLLP;
    return HAL_OK;
}
HAL_StatusTypeDef HAL_RCC_ClockConfig(const RCC_ClkInitTypeDef *clk, uint32_t latency) {
    observations[2] = clk->SYSCLKSource == RCC_SYSCLKSOURCE_PLLCLK;
    observations[3] = clk->AHBCLKDivider == RCC_SYSCLK_DIV1;
    observations[4] = clk->APB1CLKDivider == RCC_HCLK_DIV2;
    observations[5] = clk->APB2CLKDivider == RCC_HCLK_DIV1;
    return HAL_OK;
}

void probe_clock(uint32_t unused) { SystemClock_Config(); }

HAL_StatusTypeDef HAL_ADC_Init(ADC_HandleTypeDef *h) {
    HAL_ADC_MspInit(h);
    observations[0] = h->Init.ClockPrescaler == ADC_CLOCK_SYNC_PCLK_DIV4;
    observations[1] = h->Init.Resolution == ADC_RESOLUTION_12B;
    return HAL_OK;
}
HAL_StatusTypeDef HAL_ADC_ConfigChannel(ADC_HandleTypeDef *h, ADC_ChannelConfTypeDef *channel) {
    observations[2] = channel->SamplingTime == ADC_SAMPLETIME_15CYCLES;
    return HAL_OK;
}
void probe_peripherals(uint32_t unused) {
    PCD_HandleTypeDef usb = {0};
    usb.Instance = USB_OTG_FS;
    HAL_NVIC_SetPriorityGrouping(NVIC_PRIORITYGROUP_4);
    NVIC->IP[DMA2_Stream0_IRQn] = NVIC->IP[TIM4_IRQn] = NVIC->IP[OTG_FS_IRQn] = 0xf0;
    MX_DMA_Init();
    MX_ADC1_Init();
    MX_TIM4_Init();
    HAL_PCD_MspInit(&usb);
    observations[3] = hdma_adc1.Instance == DMA2_Stream0;
    observations[4] = hdma_adc1.Init.Direction == DMA_PERIPH_TO_MEMORY &&
                      hdma_adc1.Init.MemInc == DMA_MINC_ENABLE &&
                      hdma_adc1.Init.MemDataAlignment == DMA_MDATAALIGN_HALFWORD;
    observations[5] = NVIC->IP[DMA2_Stream0_IRQn];
    observations[6] = NVIC->IP[TIM4_IRQn];
    observations[7] = NVIC->IP[OTG_FS_IRQn];
}

void probe_dma(uint32_t error) {
    configure(CCD_DEFAULT_INTEGRATION_US);
    int first = ccd_active_slot;
    observations[0] = ccd_integration_us;
    observations[1] = dma_length;
    observations[2] = dma_buffer;
    observations[3] = dma_buffer == (uint32_t)ccd_frame_slots[first].packet.samples;
    HAL_ADC_ConvCpltCallback(&hadc1);
    observations[4] = ccd_frame_slots[first].ready;
    ArmFrameCapture();
    int second = ccd_active_slot;
    TIM2->CR1 |= TIM_CR1_CEN;
    ADC1->CR2 |= ADC_CR2_EXTEN | ADC_CR2_ADON;
    /* DMA2 LISR is read-only on the MCU; seed the emulator's peripheral state. */
    *(volatile uint32_t *)&DMA2->LISR = DMA_LISR_TCIF0;
    ADC1->SR = error == 1 ? ADC_SR_OVR : 0;
    hdma_adc1.ErrorCode = error == 2 ? HAL_DMA_ERROR_TE : HAL_DMA_ERROR_NONE;
    CCD_AdcDmaIrqBegin();
    observations[5] = TIM2->CR1 & TIM_CR1_CEN;
    observations[6] = ADC1->CR2 & (ADC_CR2_EXTEN | ADC_CR2_ADON);
    HAL_ADC_ConvCpltCallback(&hadc1);
    observations[7] = ccd_frame_slots[second].ready;
    observations[8] = ccd_timing_fault;
}

void probe_slots(uint32_t unused) {
    configure(100);
    ccd_active_slot = -1;
    for (unsigned i = 0; i < 4; ++i) {
        int slot = AcquireFrameSlot();
        if (slot < 0) return;
        observations[i] = slot + 1;
        ccd_frame_slots[slot].ready = 1;
        ccd_frame_slots[slot].packet.samples[0] = 19 + i;
    }
    ccd_sending_slot = 0;
    ccd_frame_slots[0].ready = 0;
    ArmFrameCapture();
    TIM4->CNT = 20;
    HAL_TIM_PWM_PulseFinishedCallback(&htim4);
    observations[4] = ccd_active_slot + 1;
    observations[5] = ccd_dropped_frame_count;
    observations[6] = ccd_frame_slots[0].packet.samples[0];
    ReleaseFrameSlot(3);
    observations[7] = AcquireFrameSlot() + 1;
}

void probe_rearm(uint32_t unused) {
    configure(100);
    HAL_ADC_ConvCpltCallback(&hadc1);
    TIM4->CNT = TIM4->ARR - 1;
    PollCaptureArm();
    observations[0] = ccd_active_slot + 1;
    TIM4->CNT = 1000;
    TIM4->SR = 0;
    PollCaptureArm();
    observations[1] = ccd_active_slot + 1;
    ccd_requested_us = 200;
    PollCaptureArm();
    observations[2] = ccd_reconfigure_ready;
    HAL_ADC_ConvCpltCallback(&hadc1);
    PollCaptureArm();
    observations[3] = ccd_reconfigure_ready;
    observations[4] = ccd_integration_us;
    TIM3->CNT = 30;  /* Idle between shutter pulses when the main loop polls. */
    PollTimingCommands();
    observations[5] = ccd_integration_us;
    int slot = ccd_active_slot;
    HAL_ADC_ConvCpltCallback(&hadc1);
    observations[6] = ccd_frame_slots[slot].ready;
}

void probe_stop(uint32_t unused) {
    configure(100);
    TIM2->CR1 |= 1; TIM3->CR1 |= 1; TIM4->CR1 |= 1;
    TimingDmaError(&hdma_tim3_up);
    observations[0] = ccd_timing_fault;
    stops = 0;
    PollTimingCommands();
    observations[1] = (TIM1->CR1 | TIM2->CR1 | TIM3->CR1 | TIM4->CR1) & TIM_CR1_CEN;
    observations[2] = stops;
    observations[3] = ccd_active_slot + 1;
}

void probe_transmit(uint32_t accept) {
    ccd_integration_us = 100;
    PrepareFrameHeader(0, 0xfffffffeU, 1);
    ccd_frame_slots[0].flags = 1;
    for (unsigned i = 0; i < CCD_LINE_SAMPLE_COUNT; ++i) ccd_frame_slots[0].packet.samples[i] = i;
    usb_accept = accept;
    observations[0] = SendFrameSlot(0) == USBD_BUSY;
    observations[1] = ticks;
    observations[2] = tx_size;
    observations[3] = (uint32_t)&ccd_frame_slots[0].packet;
}

void probe_frame_ids(uint32_t unused) {
    ccd_icg_cycle_counter = 0xfffffffeU;
    configure(100);
    for (unsigned i = 0; i < 3; ++i) {
        observations[i] = ccd_frame_slots[ccd_active_slot].packet.header.frame_id;
        TIM4->CNT = 20;
        HAL_TIM_PWM_PulseFinishedCallback(&htim4);
        HAL_ADC_ConvCpltCallback(&hadc1);
        ArmFrameCapture();
    }
}
