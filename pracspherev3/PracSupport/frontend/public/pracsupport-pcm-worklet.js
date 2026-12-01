class PracSupportPcmProcessor extends AudioWorkletProcessor {
    constructor() {
        super();

        this._buffer = [];
        this._targetSamples = 1600;
    }

    process(inputs) {
        const input = inputs[0];

        if (!input || !input[0]) {
            return true;
        }

        const channel = input[0];

        for (let index = 0; index < channel.length; index += 1) {
            const value = Math.max(
                -1,
                Math.min(
                    1,
                    channel[index]
                )
            );

            this._buffer.push(
                value < 0
                    ? value * 0x8000
                    : value * 0x7fff
            );
        }

        while (this._buffer.length >= this._targetSamples) {
            const frame = this._buffer.splice(
                0,
                this._targetSamples
            );

            const pcm = new Int16Array(
                frame.length
            );

            for (let index = 0; index < frame.length; index += 1) {
                pcm[index] = frame[index];
            }

            this.port.postMessage(
                pcm.buffer,
                [
                    pcm.buffer,
                ]
            );
        }

        return true;
    }
}

registerProcessor(
    "pracsupport-pcm-processor",
    PracSupportPcmProcessor
);