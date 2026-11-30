/*
 * core_hardware_UART.h
 *
 *  Created on: Jul 7, 2022
 *      Author: Dustin Lehmann
 */

#ifndef CORE_HARDWARE_UART_CORE_HARDWARE_UART_H_
#define CORE_HARDWARE_UART_CORE_HARDWARE_UART_H_

#include "../../core_includes.h"
#include "../../utils/core_utils.h"

#if CORE_CONFIG_USE_UART

enum core_hardware_UART_CB_ID {
	CORE_HARDWARE_UART_CB_RX
};

enum core_hardware_UART_state {
	CORE_HARDWARE_UART_STATE_NONE,
	CORE_HARDWARE_UART_STATE_INIT,
	CORE_HARDWARE_UART_STATE_RUN,
	CORE_HARDWARE_UART_STATE_ERROR,
};

enum core_hardware_UART_mode {
	CORE_HARDWARE_UART_MODE_POLL,
	CORE_HARDWARE_UART_MODE_IT,
	CORE_HARDWARE_UART_MODE_DMA,
};

typedef struct core_hardware_UART_config {
	core_hardware_UART_mode mode = CORE_HARDWARE_UART_MODE_DMA;
	uint8_t cobs_encode_rx = 1;
	uint8_t cobs_encode_tx = 1;
	uint8_t queues = 1;
} core_hardware_UART_config;

typedef struct core_hardware_UART_callbacks_t {
	core_utils_Callback<void, void> rx;
} core_hardware_UART_callbacks_t;

/* =========================================================================== */
void uartRxCmpltDMA_callback(UART_HandleTypeDef *huart, uint16_t size);
void uartTxCmplt_callback(UART_HandleTypeDef *huart);
void uartError_callback(UART_HandleTypeDef *huart);
extern core_hardware_UART_config core_hardware_uart_std_config;

/* Disable the DMA half-transfer interrupt of the RX channel/stream. Written as a plain
 * assignment (not |= / &=) to avoid the C++20 volatile compound-assignment warning. */
static inline void core_hardware_uart_disableHalfTransferIt(DMA_HandleTypeDef *hdma) {
#if defined(CORE_CONFIG_MCU_STM32H7) || defined(CORE_CONFIG_MCU_STM32F4)
	DMA_Stream_TypeDef *s = static_cast<DMA_Stream_TypeDef*>(hdma->Instance);
	s->CR = s->CR & ~(DMA_IT_HT);
#else
	DMA_Channel_TypeDef *c = static_cast<DMA_Channel_TypeDef*>(hdma->Instance);
	c->CCR = c->CCR & ~(DMA_IT_HT);
#endif
}
extern uint8_t num_uarts;
/* =========================================================================== */

/* =========================================================================== */
class UART {
public:
	UART() {

	}

	virtual void rxFunction(uint16_t len) {

	}
	virtual void txFunction() {
	}
	virtual void errorFunction() {
	}

	virtual UART_HandleTypeDef* get_huart() {
		return NULL;
	}
};

/* =========================================================================== */
extern UART *uarts[CORE_CONFIG_MAX_UARTS];
/* ============================================================================= */

template<int num_buffers, int size_buffers>
class core_hardware_UART: public UART {
public:

	core_hardware_UART() {

	}

	/* ------------------------------------------------------------------------- */
	void init(UART_HandleTypeDef *huart) {
		this->init(huart, core_hardware_uart_std_config);
	}

	/* ------------------------------------------------------------------------- */
	void init(UART_HandleTypeDef *huart, core_hardware_UART_config config) {

		this->huart = huart;

		this->config = config;
		if (this->huart == NULL) {
			core_ErrorHandler(1);
		}
		HAL_UART_RegisterRxEventCallback(this->huart, uartRxCmpltDMA_callback);
		HAL_UART_RegisterCallback(this->huart, HAL_UART_TX_COMPLETE_CB_ID, uartTxCmplt_callback);
		HAL_UART_RegisterCallback(this->huart, HAL_UART_ERROR_CB_ID, uartError_callback);
		core_hardware_uart_disableHalfTransferIt(this->huart->hdmarx);

		this->state = CORE_HARDWARE_UART_STATE_INIT;

		uarts[num_uarts] = this;
		num_uarts++;
	}
	/* ------------------------------------------------------------------------- */
	void start() {
		if (this->state != CORE_HARDWARE_UART_STATE_INIT) {
			core_ErrorHandler(2);
		}

		if (this->config.mode == CORE_HARDWARE_UART_MODE_DMA) {
			this->startReceiveDMA();
		} else {
			core_ErrorHandler(3);
		}
		this->state = CORE_HARDWARE_UART_STATE_RUN;
	}
	/* ------------------------------------------------------------------------- */
	void reset() {
//		HAL_UART_DMAStop(this->huart);
		HAL_UART_Abort(this->huart);
		this->state = CORE_HARDWARE_UART_STATE_INIT;
		this->start();
	}
//	void stop();
	/* ------------------------------------------------------------------------- */
	void send(uint8_t *data, uint16_t len) {
		if (this->state != CORE_HARDWARE_UART_STATE_RUN) {
			core_ErrorHandler(4);
		}

		if (this->config.mode != CORE_HARDWARE_UART_MODE_DMA
				&& this->config.queues != 1) {
			// TODO Not implemented yet
			core_ErrorHandler(5);
		}

		if (this->txQueueFull()) {
			this->tx_dropped++;
			return;
		}
		if (this->config.cobs_encode_tx) {
			uint8_t len_encode = cobsEncode(data, len, this->_tx_buffer.buffer);
			this->_tx_buffer.buffer[len_encode] = 0x00;
			this->_tx_buffer.len = len_encode + 1;
			this->tx_queue.write(&this->_tx_buffer);
		} else {
			this->tx_queue.write(data, (uint8_t) len);
		}
		this->flushTx();
	}

	/* ------------------------------------------------------------------------- */
	void sendRaw(uint8_t *data, uint16_t len) {
		if (this->state != CORE_HARDWARE_UART_STATE_RUN) {
			core_ErrorHandler(4);
		}

		if (this->config.mode != CORE_HARDWARE_UART_MODE_DMA
				&& this->config.queues != 1) {
			// TODO Not implemented yet
			core_ErrorHandler(5);
		}

		if (this->txQueueFull()) {
			this->tx_dropped++;
			return;
		}
		this->tx_queue.write(data, (uint8_t) len);
		this->flushTx();
	}

	/* ------------------------------------------------------------------------- */
	/* The ring holds num_buffers - 1 entries, and the slot just read is still being sent by the DMA, so only
	 * num_buffers - 2 may wait; writing more overwrites unsent data or the buffer under transfer. */
	bool txQueueFull() {
		return this->tx_queue.available() >= num_buffers - 2;
	}

	/* Restarts a transmission that got stuck (gState busy without a completion) and sends what is queued.
	 * Call it periodically from a task. */
	void checkTransmit() {
		if (this->huart->gState != HAL_UART_STATE_READY && this->tx_queue.available() > 0
				&& HAL_GetTick() - this->_tx_start_tick > 50) {
			HAL_UART_AbortTransmit(this->huart);
			this->tx_aborts++;
		}
		this->sendNextBuffer();
	}

	uint32_t tx_dropped = 0;       // messages not sent because the queue was full
	uint32_t tx_aborts = 0;        // stuck transmissions restarted by checkTransmit()

	/* ------------------------------------------------------------------------- */
	int8_t available() {
		return this->rx_queue.available();
	}

	/* ------------------------------------------------------------------------- */
	void startReceiveDMA() {

		if (this->config.queues) {
			HAL_UARTEx_ReceiveToIdle_DMA(this->huart,
					&this->_rx_buffer.buffer[0], size_buffers);
			core_hardware_uart_disableHalfTransferIt(this->huart->hdmarx);
		} else {
			core_ErrorHandler(CORE_ERROR_NOT_IMPLEMENTED);
		}
	}

	/* ------------------------------------------------------------------------- */
	void rxFunction(uint16_t len) {
		if (len == 0) {
			return;
		}

		if (this->config.cobs_encode_rx) {
			len = cobsDecodeInPlace(this->_rx_buffer.buffer, len - 1);
		}

		this->_rx_buffer.len = len;
		if (this->config.queues) {
			this->rx_queue.write(&this->_rx_buffer);
		}

		if (this->_callbacks.rx.registered) {
			this->_callbacks.rx.call();
		}

		this->startReceiveDMA();
	}

	/* ------------------------------------------------------------------------- */
	/* Called from the UART interrupt on a line error (framing, noise, overrun, parity), e.g. when the other
	 * side reboots and its TX line glitches. For overrun and DMA errors the HAL has aborted the reception;
	 * without restarting it the UART would stay deaf until the next reset while sending keeps working. */
	void errorFunction() {
		this->error_count++;
		this->last_error = this->huart->ErrorCode;
		__HAL_UART_CLEAR_FLAG(this->huart, UART_CLEAR_OREF | UART_CLEAR_FEF | UART_CLEAR_NEF | UART_CLEAR_PEF);
		if (this->huart->RxState == HAL_UART_STATE_READY) {
			this->startReceiveDMA();
		}
	}

	/* Re-arms the reception if it stopped without an error callback (call it periodically as a safeguard). */
	void checkReceive() {
		if (this->state == CORE_HARDWARE_UART_STATE_RUN && this->huart->RxState == HAL_UART_STATE_READY) {
			this->restart_count++;
			this->startReceiveDMA();
		}
	}

	uint32_t error_count = 0;      // line errors since start
	uint32_t restart_count = 0;    // receptions re-armed by checkReceive()
	uint32_t last_error = 0;       // HAL_UART_ERROR_* bits of the last error

	/* ------------------------------------------------------------------------- */
	void registerCallback(core_hardware_UART_CB_ID callback_id,
			core_utils_Callback<void, void> callback) {
		if (callback_id == CORE_HARDWARE_UART_CB_RX) {
			this->_callbacks.rx = callback;
		}
	}

	/* ------------------------------------------------------------------------- */
	UART_HandleTypeDef* get_huart() {
		return this->huart;
	}
	/* ------------------------------------------------------------------------- */
	core_hardware_UART_state state = CORE_HARDWARE_UART_STATE_NONE;
	core_hardware_UART_config config;
	UART_HandleTypeDef *huart;
	core_utils_BufferQueue<num_buffers, size_buffers> rx_queue;
	core_utils_BufferQueue<num_buffers, size_buffers> tx_queue;

private:

	core_hardware_UART_callbacks_t _callbacks;
	uint8_t _rx_encode_buf[size_buffers + 10];
	uint8_t _tx_encode_buf[size_buffers + 10];
	core_utils_Buffer<size_buffers> _rx_buffer;
	core_utils_Buffer<size_buffers> _tx_buffer;
	uint32_t _tx_start_tick = 0;

	/* ------------------------------------------------------------------------- */
	/* Non-blocking: starts the next queued buffer if the UART is idle; otherwise the
	 * TX-complete interrupt (txFunction) sends the remaining buffers one after the other. */
	void flushTx() {
		this->sendNextBuffer();
	}
	/* ------------------------------------------------------------------------- */
	void txFunction() {
		this->sendNextBuffer();
	}

	/* ------------------------------------------------------------------------- */
	/* Called from tasks (flushTx) and from the TX-complete interrupt (txFunction): with interrupts off, so that
	 * the two cannot both take a buffer and start a DMA transfer, which could leave gState busy for good. */
	void sendNextBuffer() {
		uint32_t primask = __get_PRIMASK();
		__disable_irq();
		if (this->tx_queue.available() && this->huart->gState == HAL_UART_STATE_READY) {
			uint8_t *buffer = NULL;
			uint8_t len = this->tx_queue.read(&buffer);
			this->_tx_start_tick = HAL_GetTick();
			HAL_UART_Transmit_DMA(this->huart, buffer, len);
		}
		__set_PRIMASK(primask);
	}


}
;
#endif



/**
 * @brief Resets the UART peripheral and clears all flags.
 * @param huart Pointer to a UART_HandleTypeDef structure that contains
 *              the configuration information for the specified UART module.
 */


#endif /* CORE_HARDWARE_UART_CORE_HARDWARE_UART_H_ */
