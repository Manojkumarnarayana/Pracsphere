export class ToastReaderComponent {
  read(): string[] {
    return Array.from(
      document.querySelectorAll<HTMLElement>('[role="alert"], .toast, .mat-snack-bar-container, .notification')
    )
      .map(element => element.innerText.trim())
      .filter(Boolean);
  }

  has(text: string): boolean {
    const needle = text.toLowerCase();
    return this.read().some(message => message.toLowerCase().includes(needle));
  }
}

