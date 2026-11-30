import React, { Fragment } from 'react';

/** Reveals text one word at a time, from blurred to sharp. */
export function BlurText({ text, startIndex = 0 }: { text: string; startIndex?: number }) {
  return (
    <>
      {text.split(' ').map((word, index) => (
        <Fragment key={index}>
          {index > 0 && ' '}
          <span className="blur-word" style={{ '--word-delay': `${(startIndex + index) * 120 + 100}ms` } as React.CSSProperties}>{word}</span>
        </Fragment>
      ))}
    </>
  );
}
