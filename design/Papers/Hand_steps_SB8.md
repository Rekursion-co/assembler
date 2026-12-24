# Two work steps by hand for the board SB8

The machine does the long part, a person with a checked tool does the part that needs a measured force.

## CR1, crimps of the leads

Wire UL1007 AWG 20 in terminal Molex 43030-0001. Limits of the maker, sheet ATS-639004500.

1. Every lead: look at both ends with the lens. Strands stand 0.2 to 0.8 mm out in front, none lies beside the crimp, the sleeve sits in its claws.
2. Every lead: hang one terminal on the hook of the force gauge, hold the other end in the wire clamp, pull slowly to 30 N, wait 5 seconds. Nothing moves. This is half of what the crimp has to hold, so it does no harm.
3. First and last lead of each run, and every tenth: height over the strands with the crimp micrometer, blade on top and point below, both ends. It has to be 0.91 to 0.99 mm. Outside: stop, set the lower die, throw away every lead since the last good measurement.
4. First lead after a change of die, wire or strip: pull it apart. It has to hold at least 57.9 N.

The press does not record its force. By our estimate one crimp needs about a third of what the press can give, and the position error of its motor then changes by only two or three counts of the encoder. That tells nothing about a missing strand. Pull and height do. A load cell under each die would be the next step when more than some hundred leads a day are made.

## TQ1, the four screws M3x10

N11 has run the screw down and stopped one turn before the head touches.

1. Set the torque screwdriver to 0.5 Nm. Check the number again before each board.
2. Turn slowly and count. The head touches after about one turn. The tool clicks between three quarters of a turn and one and a half turns after you have started.
3. It clicks earlier: the screw stands crooked in the thread or on the ground of the hole. Take it out and look at insert and screw.
4. It has not clicked after one and a half turns: the insert turns or the thread is gone. New foot.
5. Write turns and result on the form.

0.5 Nm gives about 800 N in the screw, less than a third of what M3 of class 8.8 may carry. The board lies on the brass, so the plastic does not carry this force.

Form: [hand_steps_form.csv](hand_steps_form.csv). Trials P01 and P06 show whether the two steps do what they promise. They have not been made.
