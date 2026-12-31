import { TestBed } from '@angular/core/testing';
import { Api } from '../../core/api';
import { PostDialog } from './post-dialog';

describe('PostDialog', () => {
  it('lets clicks inside the dialog through, so Send works', () => {
    TestBed.configureTestingModule({ providers: [{ provide: Api, useValue: {} }] });
    const fixture = TestBed.createComponent(PostDialog);
    fixture.componentRef.setInput('place', { name: 'Pluit', lat: -6.12, lon: 106.79 });
    fixture.detectChanges();
    const click = new MouseEvent('click', { bubbles: true, cancelable: true });
    fixture.nativeElement.querySelector('label').dispatchEvent(click);
    expect(click.defaultPrevented).toBe(false);
  });
});
