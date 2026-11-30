import { BrainCircuit, Stethoscope, UserRound } from 'lucide-react';

const stages = [
  { icon: UserRound, title: 'Patient', text: 'Shares an image' },
  { icon: BrainCircuit, title: 'AI screening', text: 'Highlights findings' },
  { icon: Stethoscope, title: 'Dentist', text: 'Reviews on request' },
];

/** Patient to dentist flow, with a light pulse travelling along each connector. */
export function FlowBeam() {
  return (
    <ol className="flow-beam" aria-label="How a screening moves from patient to dentist" data-reveal>
      {stages.map(({ icon: Icon, title, text }) => (
        <li key={title}>
          <span className="flow-beam-node"><Icon size={23} strokeWidth={1.6} /></span>
          <strong>{title}</strong>
          <span>{text}</span>
        </li>
      ))}
    </ol>
  );
}
